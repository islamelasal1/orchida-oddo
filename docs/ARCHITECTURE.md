# Architecture & Operations Guide

This document maps the product specification (`spec-orchida-connector.pdf`) to the
implementation and describes production deployment.

## 1. Components

| Component | Module | Spec section |
|---|---|---|
| REST API + webhook receiver | `connector/api.py`, `connector/webhooks.py` | Bi-directional paths, real-time events |
| Durable queue + worker pool | `connector/queue.py` | Asynchronous message-driven core |
| Pipeline orchestrator | `connector/orchestrator.py` | Outbound/inbound flows, failure management |
| State machine | `connector/state.py` | Pipeline diagram (posted → … → final) |
| Validation engine | `connector/validation.py` | Data governance, reliability layer |
| Mapping engine | `connector/mapping.py` | UoM → UnitCodes, tax/payment codes, partner profiles |
| Adapter framework | `connector/adapters/` | Multi-country routing without core changes |
| Orchida transport | `connector/orchida_client.py` | OAuth2 + mTLS; simulator for demo |
| Odoo client | `connector/odoo_client.py` | JSON-RPC write-back + draft vendor bills |
| Security | `connector/security.py` | Encryption, signing, keys, HMAC, RBAC |
| Audit trail | `connector/audit.py` | Who did what, from/to states |
| Legal archive | `models.Archive` | Encrypted signed envelopes + retention |
| Operations dashboard | `connector/web/` | Monitoring, DLQ, selective resend, mappings |
| Odoo addon | `odoo_addon/orchida_connector/` | Everything inside Odoo screens |

## 2. Document lifecycle

```
posted → queued → preparing → signed → submitted → synced → accepted
                     │            │         │
                     │            │         └→ rejected ──  (authority verdict)
                     │            └→ retrying ─(backoff)─┐│
                     └→ dead_letter ←── exhausted ───────┘│
                              ▲                           │
                              └──── selective resend ─────  (same record)
inbound: received → preparing → bill_created (draft vendor bill in Odoo)
```

Every transition is validated (`state.TRANSITIONS`) and written to the audit trail with
actor, from/to states and details. Final states are immutable except the audited
`rejected/dead_letter → queued` resend path.

## 3. Queue & workers

- Default broker: **database-backed durable queue** (`jobs` table). Atomic claiming
  (`UPDATE … WHERE state='pending'`) makes it safe for many workers/processes; stale
  `running` jobs are recovered on startup. Zero external dependencies — ideal for dev,
  demo and single-node production.
- Production scale-out: the `Job` contract is broker-agnostic. Point workers at
  **Redis/RabbitMQ + Celery/RQ** by replacing `queue.enqueue/claim_next` with broker
  publishes/consumes (optional extras `pip install .[redis]` / `.[rabbitmq]`). Workers are
  stateless; add nodes horizontally for month-end batch pressure (roadmap item).
- Retry policy: `delay = base·2^(attempt−1) + U(0, base/2)`, capped (default 300 s),
  max attempts default 5. Validation failures never retry (they would be rejected again);
  transport 5xx/timeouts do; 4xx is permanent.

## 4. Webhooks (Orchida → connector)

`POST /api/v1/webhooks/orchida`

Headers: `X-Orchida-Company` (company code), `X-Orchida-Timestamp` (unix seconds),
`X-Orchida-Signature` = `HMAC_SHA256(secret, timestamp + "." + raw_body)` hex.
Skew window ±300 s (replay protection). Every delivery is logged (`webhook_deliveries`),
then applied idempotently.

Event types:

```jsonc
{"type":"document.status","submission_uuid":"…","status":"synced|accepted|rejected",
 "code":"ETA-BR-0142","reason":"…","authority_ref":"EG-…"}
{"type":"supplier_invoice","payload":{ "name":"SUP-…", "partner":{…},
 "lines":[{"name":"…","uom_code":"EA","tax_code":"T1","quantity":1,"unit_price":100}], …}}
{"type":"alert","message":"…","message_en":"…"}
```

The Odoo addon also exposes `/orchida/webhook` (same HMAC contract) for deployments that
push status directly into Odoo instead of JSON-RPC write-back.

## 5. REST API reference (v1)

Auth: `Authorization: Bearer <key>` or `X-API-Key`. Roles: `admin` > `accountant` ≈
`integration` > `viewer`. Company-scoped keys see only their company (hard isolation).

| Method & path | Role | Purpose |
|---|---|---|
| `POST /documents` | integration | Odoo posting hook → enqueue outbound invoice/credit note (202) |
| `GET /documents` | viewer | List/filter (`company_id,state,direction,q,limit,offset`) |
| `GET /documents/{id}` | viewer | Detail + timeline + archive metadata + decrypted payload |
| `POST /documents/{id}/resend` | accountant | Selective resend with optional `corrections` |
| `GET /dead-letter` | viewer | DLQ with exact rejection reasons |
| `GET /archives/{id}` | accountant | Decrypted envelope + live signature verification |
| `POST /webhooks/orchida` | public+HMAC | Status / supplier invoice / alert ingestion |
| `GET /stats` | viewer | KPIs, pipeline counts, queue depth, acceptance rate, latency |
| `GET /events`, `GET /audit` | viewer | Live feed / full audit trail |
| `GET/POST /companies`, `POST /companies/{id}/rotate-key` | admin | Provisioning & key rotation |
| `GET/PUT /mappings/{company_id}` | viewer/accountant | UoM/tax/payment mapping tables |
| `GET /partners/{company_id}` | viewer | Partner tax profiles & issues |
| `GET /adapters` | viewer | Registered authority adapters |
| `GET /odoo/moves` | viewer | Simulated Odoo mirror (demo) |
| `POST /demo/generate`, `/demo/inbound`, `/demo/batch`, `/demo/autopilot` | admin | Demo traffic controls |
| `POST /documents/batch`, `GET /batches`, `GET /batches/{id}` | integration/viewer | Bulk submission + progress/completion |
| `GET /reports/tax?company_id&date_from&date_to&format=csv\|json&all_states` | accountant | Authority-aligned tax report export |
| `POST /tax/calculate` | viewer | Live tax-engine breakdown preview |
| `GET /setup/templates`, `POST /setup/company` | viewer/admin | Per-country onboarding wizard |
| `GET /validation/rules`, `GET/PUT /companies/{id}/validation` | viewer/admin | Flexible rule catalog + overrides |
| `PUT /companies/{id}` | admin | Alert recipients & notification channels |
| `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` | viewer | In-app notification center |
| `GET /outbox` | admin | Email/SMS delivery log |

`corrections` for resend: `{"partner_vat": "…", "payment_method": "credit",
"lines": [{"index":0, "uom":"Units", "tax":"standard_vat"}]}` — totals are recomputed
after line edits; the demo `simulate` flag is stripped so resends take the clean path.

## 6. Security model

- **At rest**: `Document.payload`, audit details, partner issues, archives, company
  secrets and signing keys are Fernet-encrypted (`EncryptedJSON` type decorator). Verify
  with `tests/test_security.py::test_payload_encrypted_at_rest` (raw SQLite is ciphertext).
- **Signing**: per-company ECDSA P-256 keypair; the exact submitted envelope bytes are
  signed; signature + fingerprint + encrypted envelope retained (`archives`, default 7y).
- **Transit**: TLS everywhere; production Orchida transport supports **mTLS**
  (`ORCHIDA_TLS_CERT/KEY`) and **OAuth2 client-credentials** with token caching/refresh.
- **Keys**: integration keys stored SHA-256 hashed, prefix shown for identification,
  rotation revokes old keys immediately; dashboard admin token via `ORCHIDA_ADMIN_TOKEN`.
- **RBAC + isolation**: role checks per endpoint; company-scoped keys cannot read or act
  on another company's data (tested). Odoo addon adds `Orchida: User/Manager` groups and a
  multi-company record rule for sync logs.

## 7. Odoo addon (Odoo 17)

Install `odoo_addon/orchida_connector` (copy into your addons path, update apps list,
install "Orchida Odoo Connector — e-Invoicing"). Configure per company under
**Settings → Accounting → Orchida e-Invoicing Connector**.

- `account.move.action_post` override submits posted customer invoices/credit notes to the
  connector with an 8 s timeout; **posting never fails or blocks** on connector errors
  (state `connection_error` + chatter note + manual resend button).
- New fields on invoices: sync state statusbar, document/submission IDs, last error,
  e-invoice payment method; smart button opens the operations dashboard.
- Inbound: the connector creates **draft vendor bills** via JSON-RPC (`account.move`
  `in_invoice`, partner matched/created by VAT).
- `orchida.sync.log` + menu **Accounting → Orchida e-Invoicing → Sync Log**.
- Optional direct webhook receiver `/orchida/webhook` (HMAC verified).

## 8. Configuration (env)

| Variable | Default | Meaning |
|---|---|---|
| `ORCHIDA_DEMO` | `1` | Demo mode: simulators + seed + autopilot |
| `ORCHIDA_TRANSPORT` | `sim` in demo, else `http` | Orchida transport |
| `ORCHIDA_BASE_URL` | — | Real Orchida API base URL |
| `ORCHIDA_TLS_CERT` / `ORCHIDA_TLS_KEY` | — | mTLS client certificate/key |
| `ORCHIDA_DATABASE_URL` | `sqlite:///data/connector.db` | SQLAlchemy URL (Postgres ready) |
| `ORCHIDA_DATA_DIR` | `data` | Keys/DB directory (keep private!) |
| `ORCHIDA_ADMIN_TOKEN` | `orchida-admin-demo` | Dashboard admin key — change in production |
| `ORCHIDA_FERNET_KEY` | auto-generated in data dir | At-rest encryption key |
| `ORCHIDA_WORKERS` | `2` | Background worker threads |
| `ORCHIDA_RETRY_BASE` / `ORCHIDA_RETRY_MAX` | `2` / `5` | Backoff base seconds / max attempts |
| `ORCHIDA_AUTOPILOT` / `ORCHIDA_AUTOPILOT_INTERVAL` | `1` / `7` | Demo traffic generator |
| `ORCHIDA_SIM_INLINE` | `0` | Deterministic inline callbacks (tests) |
| `ORCHIDA_SMTP_HOST/PORT/USER/PASSWORD/FROM/TLS` | — | Email notifications (unset ⇒ outbox logging) |
| `ORCHIDA_SMS_PROVIDER_URL/TOKEN` | — | SMS notifications via HTTP provider (unset ⇒ outbox logging) |
| `ORCHIDA_CERT_CHECK_INTERVAL` | `300` | Certificate-expiry checker interval (seconds) |
| `ORCHIDA_TAX_ENGINE_URL` | — | Remote tax engine endpoint (unset ⇒ local computation) |

## 9. Roadmap features (implemented)

- **Batch processing**: `POST /documents/batch` enqueues up to 500 documents in one
  transaction; workers drain concurrently. Completion is detected as documents finalize
  (`check_batch_completion`) and fires a multi-channel notification. Horizontal scaling:
  run `python3 scripts/worker.py` on any node sharing the database — jobs are claimed
  atomically, so capacity adds linearly without duplication.
- **Tax engines**: `tax_engines.compute()` returns per-line/per-code breakdowns. Local
  mode is deterministic from the authority rate table; set `ORCHIDA_TAX_ENGINE_URL` to
  delegate to a remote engine (falls back to local on failure). Used by reports and
  `POST /tax/calculate`.
- **Reports**: `GET /reports/tax` builds rows with country-specific tax columns
  (EG: T1…Z1; SA/AE/OM: S/Z/E/O; MA: TVA20/TVA10/…), credit notes negative, a TOTAL row
  in CSV, UTF-8 BOM for Excel Arabic. Default scope: accepted/synced/submitted documents;
  `all_states=true` includes rejected/DLQ for audit.
- **Setup wizard**: `GET /setup/templates` exposes per-country templates (TIN pattern,
  currency, adapter, validation defaults); `POST /setup/company` provisions signing
  identity, mappings, keys and returns the integration key + webhook secret once.
- **Notifications**: `notifications.notify()` fans out to in-app + email + SMS per
  company channel config. Triggers: authority rejection, dead-letter, batch completion,
  certificate expiry (checker thread, once per 24h per company, ≤30 days). Demo mode
  logs email/SMS to `outbox_messages`; production sends via SMTP (`ORCHIDA_SMTP_*`) and
  an SMS HTTP provider (`ORCHIDA_SMS_PROVIDER_URL/TOKEN`).
- **Flexible validation**: per-company `validation_overrides` supports `disabled_rules`,
  numeric thresholds, and `per_type` scoping (e.g. relax buyer-TIN for credit notes).
  The rule catalog is exposed at `GET /validation/rules`; structural schema checks
  cannot be disabled.

## 10. Demo simulators

`SimulatedOrchida` issues OAuth2-style tokens, accepts submissions, and pushes signed
webhooks (`synced` → `accepted`/`rejected`) after a short latency. Scenario injection via
the payload's `simulate` field: `ok`, `rejected` (authority error ETA-BR-0142), `flaky`
(503 on first two attempts), `outage` (always 503 → DLQ). `SimulatedOdoo` mirrors
`account.move` rows (posted invoices + created draft bills) so the dashboard's Odoo view
shows exactly what users would see inside Odoo. Both are replaced by real clients when
`ORCHIDA_DEMO=0` (and per-company `odoo_url` for JSON-RPC).
