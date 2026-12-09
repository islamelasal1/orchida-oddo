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
| Mapping engine | `connector/mapping.py` | UoM → UnitCodes, tax/payment codes, partner profiles, discounts + document-level fees (spec fig. 1) |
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

- Default broker: **database-backed queue** (`jobs` table), with conditional UPDATE
  claiming. Recovery currently resets **all** running jobs at process startup, not
  just jobs owned by a dead process. Use a single connector process; a second
  concurrent process may duplicate active work.
- Redis and RabbitMQ adapters exist, but are **not yet proven safe for horizontal
  production scaling**. Redis/RabbitMQ DB claims are not compare-and-swap; startup
  recovery can reclaim another live worker's job; broker publish after DB commit is
  not a transactional outbox, so a publish failure can strand a pending DB job.
  RabbitMQ publish/ack failure windows and the absence of distributed leases also
  need hardening. Do not rely on Redis flush/restart to automatically re-dispatch
  every pending database row.
- Unexpected handler crashes retry, and on exhaustion move the corresponding
  non-final document to dead letter and write a `worker_crash_exhausted` audit
  event. This fallback does not currently send a notification or update Odoo.
- Retry policy: `delay = base·2^(attempt−1) + U(0, base/2)`, capped (default 300 s),
  max attempts default 5. Validation failures never retry (they would be rejected again);
  transport 5xx/timeouts do; 4xx is permanent.

## 4. Webhooks (Orchida → connector)

`POST /api/v1/webhooks/orchida`

Headers: `X-Orchida-Company` (company code), `X-Orchida-Timestamp` (unix seconds),
`X-Orchida-Signature` = `HMAC_SHA256(secret, timestamp + "." + raw_body)` hex.
Skew window ±300 s limits the replay window; it does **not** by itself prevent
replays. Signature checks reject missing secrets and malformed HMACs. The connector
limits webhook bodies to 1 MiB. Authenticated supplier events are deduplicated per
company in `supplier_webhook_receipts`; status callbacks are idempotent when repeated
and late terminal transitions are ignored. Alert events are not deduplicated. Every
normal-sized attempt is logged in `webhook_deliveries`.

Event types:

```jsonc
{"type":"document.status","submission_uuid":"…","status":"synced|accepted|rejected",
 "code":"ETA-BR-0142","reason":"…","authority_ref":"EG-…"}
{"type":"supplier_invoice","event_id":"provider-stable-event-id","payload":{ "name":"SUP-…", "partner":{…},
 "lines":[{"name":"…","uom_code":"EA","tax_code":"T1","quantity":1,"unit_price":100}], …}}
{"type":"alert","message":"…","message_en":"…"}
```

For supplier events, use a stable `event_id` unique within the company. The same ID
and payload returns the existing document; the same ID with changed payload returns
409. For backwards compatibility, missing IDs are keyed by a hash of canonical
payload JSON; byte-identical invoices without IDs cannot be distinguished. Existing
historic deliveries made before this table was added are not retroactively deduplicated.
The receipt, document and job commit together (SQLite/PostgreSQL); use a controlled
schema migration where the service DB user cannot create tables. This prevents duplicate
connector documents on repeated delivery, **not** duplicate Odoo bills after a crash
between the remote bill creation and local DB commit. See [operations review](OPERATIONS_REVIEW.md).

The Odoo addon also exposes `/orchida/webhook` (same HMAC contract) for deployments that
push status directly into Odoo instead of JSON-RPC write-back. Version 17.0.1.4.0 rejects
missing submission UUIDs and invalid statuses and ignores callbacks after terminal states.
Limit request sizes at the Odoo reverse proxy, including chunked requests.

## 5. REST API reference (v1)

Auth: `Authorization: Bearer <key>` or `X-API-Key`. Roles: `admin` > `accountant` ≈
`integration` > `viewer`. Company-scoped keys see only their company (hard isolation).

| Method & path | Role | Purpose |
|---|---|---|
| `POST /documents` | integration | Odoo posting hook → enqueue outbound invoice/credit note (**202** new / **200** `{duplicate:true}` idempotent replay; a rejected replay auto-resends the same record) |
| `GET /documents` | viewer | List/filter (`company_id,state,direction,q,limit,offset`) |
| `GET /documents/{id}` | viewer | Detail + timeline + archive metadata + decrypted payload |
| `POST /documents/{id}/resend` | accountant | Selective resend with optional `corrections` |
| `GET /documents/{id}/pdf` | viewer | Printable tax-invoice PDF (shaped Arabic, QR, signature block) |
| `GET /dead-letter` | viewer | DLQ with exact rejection reasons |
| `GET /archives/{id}` | accountant | Decrypted envelope + live signature verification |
| `POST /webhooks/orchida` | public+HMAC | Status / supplier invoice / alert ingestion |
| `GET /stats` | viewer | KPIs, pipeline counts, queue depth, acceptance rate, latency |
| `GET /events`, `GET /audit` | viewer | Live feed / full audit trail |
| `GET/POST /companies`, `POST /companies/{id}/rotate-key` | admin | Provisioning & key rotation |
| `GET/PUT /mappings/{company_id}` | viewer/accountant | UoM/tax/payment mapping tables |
| `GET /partners/{company_id}` | viewer | Partner tax profiles & issues |
| `PUT /partners/{company_id}/{partner_id}` | accountant | Customize tax profile (name, tax_id, buyer_type, address…) |
| `POST /partners/{company_id}/{partner_id}/fix-resend` | accountant | Fix partner + selectively resend all their DLQ docs (no duplicates) |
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
| `GET /metrics` | public | Prometheus text exposition (docs by state, queue depth, DLQ, unread notifications, failed outbox, uptime) |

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

Several operational actions are available inside Odoo; see the limitations and operations review. The addon
(v17.0.1.1.0) exposes every connector capability without leaving Odoo:

- `account.move.action_post` override submits posted customer invoices/credit notes to the
  connector; **posting never fails or blocks** on connector errors (state
  `connection_error` + chatter note + manual resend button).
- New fields on invoices: sync state statusbar, document/submission IDs, last error,
  e-invoice payment method; smart button opens the operations dashboard.
- **Resend** (`action_orchida_resend`) and **Fix & Resend** wizard
  (`orchida.resend.wizard`): the accountant corrects buyer VAT / payment method and
  selectively resends — no duplicate records, no general-ledger impact.
- **PDF** (`action_orchida_download_pdf`): fetches `GET /documents/{id}/pdf`, attaches it
  to the invoice and downloads it.
- **Batch** (`action_orchida_batch_send`, bound to the invoice list): select posted
  invoices → "Send to Orchida (batch)" → `POST /documents/batch` (response maps each
  `odoo_id` to its connector document).
- **Tax report** wizard (`orchida.tax.report.wizard`, menu → Tax Report): period + CSV/JSON
  → `GET /reports/tax`, attached and downloaded.
- **Partner tax profile** wizard (`orchida.partner.wizard`, button on the partner):
  resolves the company via `/me`, updates the profile and resends all the partner's
  DLQ documents (spec figure 3).
- **In-app rejection alerts**: a `mail.activity` is scheduled on the invoice when its
  state becomes `rejected`/`dead_letter` (spec: in-app notification on rejection).
- Inbound: the connector creates **draft vendor bills** via JSON-RPC (`account.move`
  `in_invoice`, partner matched/created by VAT) and attaches the original supplier
  document (JSON) for legal retention.
- `orchida.sync.log` + menu **Accounting → Orchida e-Invoicing → Sync Log / Tax Report**.
- Optional direct webhook receiver `/orchida/webhook` (HMAC and timestamp verified; duplicate/final statuses handled idempotently).

### 7.1 Real Odoo 17 E2E (verified, reproducible)

The addon is verified against a **real Odoo 17 server**, not a mock. Environment:
embedded PostgreSQL via the `pgserver` pip package (PG 16.2), Odoo 17.0 source from
GitHub, database `odoo17` with `base` + `account` + `orchida_connector` installed
(rc=0). The connector runs on :8000 and Odoo on :8069.

`scripts/odoo_e2e.py` drives all three production flows and asserts the round-trip
(exit 0 = all PASS). It is idempotent (reuses accounts/journals/taxes by natural key):

```bash
# install the addon in Odoo 17, run the connector, rotate an EG company key, then:
python3 scripts/odoo_e2e.py --eg-key <EG_INTEGRATION_KEY>
```

1. **Outbound** — post a customer invoice (2×1000 + 14% = 2280 EGP) → addon
   auto-submits → connector accepts (authority ref) → signed PDF fetched back and
   attached to the invoice in Odoo.
2. **Webhook** — a signed HMAC status webhook updates `orchida_sync_state`; a bad
   signature is rejected (401); a rejection schedules a `mail.activity`.
3. **Vendor bill** — an inbound supplier bill is created as a draft `in_invoice`
   via JSON-RPC, the partner is created/reused by VAT, the original JSON is
   attached, and sync state is written back.

Real Odoo 17 compatibility bugs this surfaced and fixed:
- `httpx≥0.28` removed top-level `cert=` → `httpx.Client(cert=…)` for OAuth2/mTLS.
- Odoo 17 settings use `<app name="account">`, not `div#account_tab` → xpath fixed.
- `account.move.line.display_type == 'product'` in Odoo 17 (not `False`) → the
  product-line filter accepts `("product", False)` or zero lines are sent (422).
- `execute_kw` needs a separate trailing kwargs dict (`fields=`/`limit=`), and
  `create()` returns `[id]` not `id` → kwargs separation + list unwrap in
  `JsonRpcOdooClient` (regression-tested in `test_transport_http.py`).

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
| `ORCHIDA_BROKER` | `db` | Message broker: `db` (zero-dependency), `redis`, or `rabbitmq` |
| `ORCHIDA_REDIS_URL` | `redis://localhost:6379/0` | Redis broker URL (when `ORCHIDA_BROKER=redis`) |
| `ORCHIDA_RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` | RabbitMQ URL (when `ORCHIDA_BROKER=rabbitmq`) |
| `ORCHIDA_PDF_FONT_DIR` | `/usr/share/fonts/truetype/dejavu` | TTF dir with DejaVuSans(.Bold) for Arabic PDF export |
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
  cannot be disabled. Round 7 added four disableable authority rules:
  `sa_note_reference` (BR-KSA-56), `sa_note_reason` (KSA-10), `om_issue_window`
  (15-day supply→issue), `eg_fx_rate` (foreign-currency EGP rate). Validation
  failures route to the DLQ (never leave the connector, attempts=0) with a
  `validation_failed` audit event carrying the issue codes/messages.

## 10. Demo simulators

`SimulatedOrchida` issues OAuth2-style tokens, accepts submissions, and pushes signed
webhooks (`synced` → `accepted`/`rejected`) after a short latency. Scenario injection via
the payload's `simulate` field: `ok`, `rejected` (authority error ETA-BR-0142), `flaky`
(503 on first two attempts), `outage` (always 503 → DLQ). `SimulatedOdoo` mirrors
`account.move` rows (posted invoices + created draft bills) so the dashboard's Odoo view
shows exactly what users would see inside Odoo. Both are replaced by real clients when
`ORCHIDA_DEMO=0` (and per-company `odoo_url` for JSON-RPC).

## 11. Production hardening (implemented)

- **Idempotent Odoo posting hook.** `POST /documents` dedups on `(company, odoo_id,
  move_type)`: a replay returns **200 `{duplicate:true, document_id, state}`** instead of
  creating a second record (new posts get 202). Replaying a move whose document sits in
  rejected/DLQ automatically performs a selective resend of that same record; other
  replays are no-ops with a `duplicate_ignored` audit entry. Network retries from the
  Odoo addon therefore never double-submit.
- **Partner fix-and-resend (spec figure 3).** Partner tax profiles are editable
  (`PUT /partners/{cid}/{pid}`); `POST …/fix-resend` resends every DLQ document of that
  partner with the corrected VAT — one click from the dashboard's Partner profiles view.
- **Printable PDF (spec format list XML·JSON·UBL·PDF).** `GET /documents/{id}/pdf`
  renders a one-page tax invoice via fpdf2 + DejaVu with proper Arabic shaping
  (arabic-reshaper + python-bidi), line/tax tables, totals, submission QR and the
  archive signature block. Font dir configurable via `ORCHIDA_PDF_FONT_DIR`.
- **Prometheus metrics.** `GET /metrics` (unauthenticated, text exposition):
  `orchida_documents_total{state=…}`, `orchida_queue_depth`, `orchida_dlq_total`,
  `orchida_notifications_unread`, `orchida_outbox_failed`, `orchida_uptime_seconds`.
- **Redis & RabbitMQ brokers.** See §3 — `ORCHIDA_BROKER=redis|rabbitmq`. The DB queue
  remains the durable ledger; the broker provides fast dispatch, delayed retries and
  in-flight recovery across worker nodes. Redis tested with fakeredis, RabbitMQ with a
  fake pika channel; point `ORCHIDA_REDIS_URL` / `ORCHIDA_RABBITMQ_URL` at real servers.

## 12. Deployment (Docker / Compose)

A production stack is provided: `Dockerfile` + `docker-compose.yml` + `.env.example`.

```bash
cp .env.example .env          # set a strong ORCHIDA_ADMIN_TOKEN
docker compose up -d          # connector + PostgreSQL + Redis
# RabbitMQ instead of Redis:
docker compose --profile rabbitmq up -d     # and set ORCHIDA_BROKER=rabbitmq in .env
# Full stack including Odoo 17 with the addon mounted:
docker compose --profile odoo up -d
```

- The image installs `.[redis,rabbitmq]` + `psycopg2-binary` and DejaVu fonts (Arabic PDF).
- Connector data (keys, optional SQLite) persists in the `connector-data` volume; the
  production DB is PostgreSQL (`postgresql+psycopg2://…`).
- `HEALTHCHECK` polls `/healthz`. Scale workers with `ORCHIDA_WORKERS` or add nodes
  running `scripts/worker.py` against the same DB + broker.
- CI (`.github/workflows/tests.yml`) runs the full pytest suite on Python 3.10/3.11/3.12
  plus an Odoo-addon Python/XML syntax job on every push and pull request.

## 13. Legal archive export & verify

`scripts/archive_export.py` exports the encrypted, signed archive envelopes to a
portable `tar.gz` + manifest, and verifies every signature on the way out. It is the
operational tool for the 7-year retention requirement (backup / hand-over / audit).

```bash
# verify only (decrypt + verify_signature for each envelope; exit 1 if any invalid)
python3 scripts/archive_export.py --verify-only --company ORCH-EG
# export a company's archive to a tar.gz + manifest (retention_years recorded)
python3 scripts/archive_export.py --company ORCH-EG --out /path/archive_backup.tar.gz
```

Each envelope is decrypted with the company Fernet key and its ECDSA signature is
verified before inclusion; the manifest records counts and `retention_years=7`.
Covered by `tests/test_archive_export.py` (subprocess CLI round-trip). Verified live
against the demo dataset: **267 envelopes valid / 0 invalid** for ORCH-EG.

## 14. Production transport contract tests

`tests/test_transport_http.py` (8 tests) exercises the **production** transports
against a real `ThreadingHTTPServer` gateway — not mocks of our own client:

- **OAuth2 client-credentials**: token grant + caching (one token call across two
  submits), `Bearer` + `X-Orchida-Company` headers on submit.
- **mTLS**: `httpx.Client(cert=…)` wiring (httpx≥0.28 compatible).
- **Error mapping**: 503 → transient (retry), 400/401 → permanent (DLQ), unreachable
  → transient.
- **JSON-RPC write-back**: `authenticate` → `execute_kw`, uid caching, status write,
  draft vendor bill with partner-by-VAT (existing id 42 / created id 43) + attachment.
  The gateway mirrors real Odoo 17 conventions (trailing kwargs dict; `create` returns
  `[id]`) so the tests catch the kwargs-separation and list-unwrap regressions.

## 15. Country compliance (round-7 research audit)

Each adapter emits the authority-correct envelope; the full audit with sources is in
[`AUDIT.md`](AUDIT.md). Summary of the verified profiles:

| Country | Format | Key correctness points |
|---|---|---|
| EG (ETA) | JSON | `unitType` (Rec-20), tax **T1** + subType V009/V001/V002/V003/V004, T4 WHT / T5–T6 stamp, nested issuer/receiver `address`, payment `terms`, gross `totalSalesAmount`, `totalItemsDiscountAmount`, foreign-currency `amountSold`/`amountEGP`/`currencyExchangeRate`, delivery weights |
| SA (ZATCA) | UBL 2.1 | **388** + `@name` 0100000/0200000, UUID/IssueTime, ICV/PIH (genesis BR-KSA-26)/QR refs, `UBLExtensions` XAdES slot, national address (KSA-3/4), per-line `TaxTotal`, `InvoicePeriod` supply date; credit note **381** + `BillingReference` (BR-KSA-56) + `PaymentMeans/InstructionNote` code 10 (KSA-10) |
| AE (FTA) | UBL 2.1 | PINT AE `urn:peppol:pint:billing-1@ae-1` + `urn:peppol:bis:billing`, EndpointID **0235**+TIN10, `TaxCurrencyCode` AED, categories S/Z/E/**AE**/O/**N**, type 380 |
| MA (DGI) | UBL 2.1 | EN 16931 base, party scheme **ICE**, IF(8)/ICE(15) pattern, advisory Mod-97 `ice_checksum_valid`, **UNCL5305** S/Z/E/O + **UNCL4461** payment codes, 10-year retention |
| OM (OTA) | UBL 2.1 | PINT OM `…@om-1`, UUID, 15-day issue window rule, QR-for-simplified guidance, 10-year retention |

- **Company national address**: `street/building_number/district/city/region/postal_code/
  plot_identification` columns, collected by the setup wizard + `POST /setup/company`,
  used by the ETA issuer address and the ZATCA seller/buyer national address.
- **Legacy-code migration**: `mapping.correct_legacy_codes` runs idempotently at startup
  (after `ensure_columns`) to repair pre-fix seeded rows (EG T4/T5/T6/Z1→T1, AE RC→AE,
  MA TVA*/EXON→UNCL5305 and 01–05→UNCL4461) without touching custom mappings.
- **Per-country retention**: `mapping.retention_years` (MA/OM 10, others 7, never below
  the configured default) is recorded on each `Archive` row.
- **Division of responsibility**: the connector produces the sign-ready legal envelope;
  Orchida performs the final cryptographic stamp (CAdES-BES / CSID ECDSA secp256k1 / QR
  TLV) and clearance/reporting. ICV/PIH/UUID/QR chain inputs are accepted per EGS unit.

## 16. Egypt-first defaults & business support (round 8)

Egypt is the default country the whole program opens on; switching country is a
Settings option, and the wizard provides sample activity codes and profiles; the correct code and
tax treatment must be checked by the business.

- **Default country**: `app_settings` table (key/value) holds `default_country`,
  seeded at startup from `ORCHIDA_DEFAULT_COUNTRY` (default **EG**) via
  `app_settings.seed_default_country` (idempotent — never overwrites an explicit
  choice). `GET /settings/app` (viewer) returns `{default_country,
  supported_countries, default_company_id}`; `PUT /settings/app` (admin) switches it
  (validates against registered adapters, 422 otherwise) and audits the change. The
  dashboard boot selects the default country's first company as the active filter,
  and the setup wizard pre-selects Egypt. The Settings screen (⚙) renders the country
  switcher + the Egypt business catalog.
- **Egypt business catalog** (`connector/egypt.py`): 100 ISIC Rev.4 activity codes
  across 15 sectors + 20 business profiles (manufacturing, contracting, healthcare,
  education, export, free-zone, restaurants, hotels, retail, IT, …). Each profile
  suggests an activity code and tax keys and sets a B2C buyer-ID threshold; the
  tax keys are informational and do not configure invoice taxes.
  Exposed at `GET /setup/eg-business`; `POST /setup/company` accepts `business_profile`
  (EG) to derive `activity_code` + validation overrides (an explicit `activity_code`
  still wins).
- **Partial Egyptian tax mappings** (`mapping.TAX_CODES["EG"]`): standard 14% (T1/V009),
  **reduced_5** 5% on production machinery/equipment/medical devices (T1/**V010**,
  Law 149/2026), zero/export (V001), free-zone (V002), exempt (V003), non-taxable
  (V004), schedule tax T2/T3, WHT T4, stamp T5/T6, and sector levies T7 entertainment /
  T8 resource fee / T9 service charge / T10 municipality fee. Percentage T7–T10 use Ent01/RD01/SC01/Mn01 respectively. Fixed,
  withholding and multiple taxes are not supported: see `EGYPT_LIMITATIONS.md`.
- **Per-line rate override**: a line `tax_rate` wins over the country rate table
  (`mapping.line_rate`), so schedule tax and sector levies carry their product/venue
  specific percentage. Honored consistently in normalize, validation totals, the ETA
  and UBL adapters, and the local tax engine.
- **Backfill migration**: `mapping.backfill_defaults` runs at startup (after
  `correct_legacy_codes`) to install newly-added default mapping keys (e.g.
  `reduced_5`) for companies provisioned before they existed — idempotent, custom
  mappings preserved.

### Egyptian safety corrections

The current e-invoice B2C ID default is EGP 25,000; explicit existing company overrides remain unchanged. An Egyptian person identifier must contain 14 digits. The Odoo addon marks multiple, grouped, fixed or negative taxes for non-disableable validation blocking; the worker also blocks mapped T3/T4/T6/T14. E-receipts and multiple taxes per line remain unsupported. Activity catalog is a subset and the wizard accepts another registered activity code without ETA verification. See [EGYPT_LIMITATIONS.md](EGYPT_LIMITATIONS.md).

### Odoo tax categories and snapshot refresh

Addon 17.0.1.3.0 adds `account.tax.orchida_tax_category` and a tax form field. An Egyptian outbound line must have a configured category; Odoo's tax percentage is transmitted as `tax_rate`. Missing categories, incompatible VAT key/rate combinations, and multiple, grouped, fixed, negative or price-included Odoo taxes are held before submission. After an accountant corrects the Odoo tax, the invoice Resend action posts a refreshed snapshot to `/documents/{id}/resend`. The connector checks its Odoo ID, invoice name and move type, keeps the same document identity, and records the refresh in the audit trail. The existing company-scoped authorization and DLQ-only rule still apply. UBL tax subtotals group by both category and rate. For configuration and unresolved limits see [EGYPT_LIMITATIONS.md](EGYPT_LIMITATIONS.md).
