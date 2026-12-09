# Orchida Odoo Connector 🔗

**أداة الربط الذكية — أتمتة الفاتورة الإلكترونية من داخل نظام Odoo**
**Bi-directional e-invoicing integration between Odoo ERP and the Orchida tax platform.**

Implementation of the product specification in [`docs/spec-orchida-connector.pdf`](docs/spec-orchida-connector.pdf):
a secure, bi-directional, **asynchronous message-driven** channel that automates the full invoice
lifecycle inside Odoo — for Egypt (ETA), UAE (FTA), KSA (ZATCA), Morocco (DGI) and Oman (OTA).

---

## العربية — نظرة سريعة

تقوم الأداة بمجرد ترحيل الفاتورة في Odoo بتمريرها تلقائياً إلى منصة أوركيديا (فواتير مبيعات أو
إشعارات خصم)، دون إدخال مزدوج. وفي الاتجاه المعاكس تُزامَن فواتير الموردين الواردة وتتحول إلى
**مسودات فواتير موردين** داخل Odoo. كل ذلك عبر نواة لا-متزامنة (طابور رسائل دائم + عمال خلفية)
مع تحديثات لحظية عبر Webhooks — دون استعلام متكرر.

**المسار الصادر:** مُرحّل في Odoo ← في الطابور ← قيد التجهيز (تعيين + تحقق) ← موقّع رقمياً/mشفّر ←
مُرسل للبوابة ← تمت المزامنة ← مقبول/مرفوض.

**المزايا المنفذة:**
- إرسال آلي مؤتمت عند الترحيل + لوحة مراقبة شاملة داخل Odoo (وحدة إضافية) ولوحة عمليات مستقلة.
- محرك تحقق ذكي (JSON-Schema + قواعد أعمال) قبل مغادرة المستند لـ Odoo.
- محرك تعيين: وحدات القياس ← UnitCodes قياسية (EA/KGM/…)، الفئات الضريبية، طرق الدفع، الخصومات والرسوم على مستوى المستند (شكل 1) — قابل للتخصيص لكل شركة.
- بنية مهائئات (Adapter Framework): مصر JSON، الخليج والمغرب UBL 2.1 XML — إضافة دولة دون مساس بالكود الأساسي.
- إعادة محاولة بأسّية (Exponential Backoff)، قوائم رسائل ميتة (DLQ) بسبب الرفض الدقيق، إعادة إرسال انتقائي دون تكرار السجلات.
- سجل تدقيق شامل (كل تحديث ومَن قام به)، أرشفة قانونية مشفّرة موقّعة (ECDSA P-256).
- عزل تام بين الشركات، صلاحيات RBAC، مفاتيح API مع تدوير، توقيع HMAC للـ Webhooks مع حماية من إعادة التشغيل.
- OAuth2 (client credentials) + دعم mTLS في النقل الإنتاجي.
- قدرات تشغيلية أولية: وسيط Redis اختياري (`ORCHIDA_BROKER=redis`)، منع تكرار المستندات عند إعادة الترحيل (Idempotency)، تعديل الملفات الضريبية للعملاء وإعادة إرسال مرفوضاتهم بضغطة واحدة، تصدير الفاتورة PDF بعربية سليمة + QR، ومقاييس Prometheus على `/api/v1/metrics`.

## Quickstart (demo mode)

```bash
pip install -r requirements.txt
python3 -m uvicorn connector.app:create_app --factory --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** — the operational dashboard (Arabic RTL / English toggle).
Demo mode seeds three companies (Cairo 🇪 / Dubai 🇦 / Riyadh 🇸), generates live traffic,
and simulates the Orchida platform + tax authority + Odoo ERP in-process, so every path is
observable: acceptance, authority rejection, validation failure, transient outages with
backoff retries, dead-letter exhaustion, selective resend, and inbound vendor bills.

- Dashboard admin token (demo): `orchida-admin-demo`
- Simulation buttons on the Overview page; per-company integration keys on the Companies page.
- Run tests: `python3 -m pytest tests/ -q` (see test output for the current count).
- **Egypt-first:** the whole program opens on Egypt (ETA) by default. Switch the default country anytime from the **Settings** screen (⚙). The wizard offers a sample activity catalog, business profiles and a field for another ETA activity code. The connector supports one percentage tax per line; fixed taxes, withholding, multiple taxes and e-receipts are not yet supported. See [Egyptian scope and safety limits](docs/EGYPT_LIMITATIONS.md).
- **Before production:** review [reliability and security risks](docs/OPERATIONS_REVIEW.md), particularly broker recovery, remote-side idempotency and concurrent outbound requests. Do not deploy multiple connector processes as an exactly-once solution.
- **Egyptian Odoo taxes:** upgrade the addon and explicitly set the Orchida category on every Egyptian tax, including zero-rated and exempt taxes. Unconfigured, multi-tax, fixed or price-included cases are held; see [configuration and limits](docs/EGYPT_LIMITATIONS.md).
- Real Odoo 17 E2E on a disposable test database: `python3 scripts/odoo_e2e.py --eg-key <KEY>`, followed by `python3 scripts/odoo_tax_e2e.py` (simulated authority; creates test invoices).

## What's inside

| Path | Purpose |
|---|---|
| `connector/` | The connector service (FastAPI + SQLAlchemy + durable queue + workers) |
| `connector/adapters/` | Adapter framework: `eta_eg` (JSON), `zatca_sa`, `fta_ae`, `dgi_ma`, `ota_om` (UBL 2.1 XML) |
| `connector/web/` | Bilingual operational dashboard (no build step) |
| `odoo_addon/orchida_connector/` | Odoo 17 addon: posting hook, tax-category configuration, sync status, resend + fix wizard, PDF, batches, reports, partner profiles, activities, webhook and RBAC |
| `tests/` | Tests: pipeline, validation, mapping, retry/DLQ, webhooks, adapters, security, isolation, API, Redis/RabbitMQ brokers, idempotency, fees, PDF, metrics, **production transport contracts (real HTTP server)**, **archive export CLI**, **research-backed compliance audit (ETA/ZATCA/PINT-AE/DGI/OTA codes, ICE, retention, legacy migration, authority rules)**, **Egypt-first defaults + business catalog + per-line tax rates** |
| `connector/egypt.py` | Egypt business support: 100 ISIC activity codes (15 sectors) + 20 illustrative business profiles and suggested tax categories |
| `docs/AUDIT.md` | Round-7 research-backed compliance audit vs the five authorities' official specs + Orchida platform (bilingual, with sources) |
| `scripts/odoo_e2e.py` | Reproducible **real Odoo 17** end-to-end: outbound invoice → accepted → PDF back; signed webhook → state; inbound vendor bill |
| `scripts/odoo_tax_e2e.py` | Disposable real Odoo 17 test: Egyptian tax classification, blocking and corrected resend against simulator |
| `scripts/archive_export.py` | Legal archive export/verify CLI (decrypt + verify ECDSA, tar.gz + manifest, 7-year retention) |
| `docs/ARCHITECTURE.md` | Architecture, production deployment (Redis/RabbitMQ, mTLS, OAuth2), API reference, real Odoo 17 E2E |
| `docs/REVIEW.md` | Bilingual review, implementation matrix and verification notes |
| `docs/spec-orchida-connector.pdf` | Original product specification (Arabic) |

## Architecture (spec → implementation)

```
            OUTBOUND (sales)                              INBOUND (purchases)
 ┌────────  post   ┌─────────────┐   claim   ┌─────────┐   ┌──────────────────┐
 │ Odoo   │ ──────► │ Durable     │ ────────► │ Workers │   │ Orchida platform │
 │ addon  │  REST   │ queue (DB / │           │ map →   │   └────────┬─────────
 └────────┘         │ Redis/RMQ)  │           │ validate│            │ webhook
      ▲             └─────────────┘           │ → sign  │            ▼ (HMAC)
      │  JSON-RPC write-back /                │ → submit│   ┌──────────────────┐
      │  draft vendor bills                   └────┬────┘   │ Webhook receiver │
      └────────────────────────────────────────────┼─────── │ verify → apply   │
                                                   ▼        │ → audit → Odoo   │
                                          ┌─────────────┐   └──────────────────┘
                                          │ Orchida API │   accepted / rejected /
                                          │ OAuth2+mTLS │   synced / alert
                                          └──────┬──────┘
                                                 ▼
                                     Tax authority (ETA/ZATCA/FTA/DGI/OTA)
```

- **Async core** — posting in Odoo returns immediately; heavy work (mapping, validation,
  signing, encryption, submission) runs on background workers. The queue is durable
  (DB-backed by default; Redis/RabbitMQ in production) and survives restarts.
- **Webhooks, not polling** — Orchida pushes `synced / accepted / rejected / alert` events,
  HMAC-SHA256 signed with a per-company secret and timestamp freshness window; see the operations review for replay and idempotency limits.
- **Failure management** — transient errors retry with exponential backoff + jitter;
  exhausted or permanently rejected documents land in the **dead-letter queue** with the
  exact reason; accountants fix fields and **selectively resend the same record** (no
  duplicates, no general-ledger impact).
- **Governance** — schema + business validation before anything leaves; per-company mapping
  tables (UoM → UN/ECE Rec 20 codes, tax categories, payment methods); partner tax profiles.
- **Security** — payloads encrypted at rest (Fernet), ECDSA P-256 signatures with encrypted
  legal archives (configurable retention), hashed API keys with rotation, RBAC
  (admin / accountant / viewer / integration), full multi-company isolation, audit trail.

## Production mode

```bash
ORCHIDA_DEMO=0 \
ORCHIDA_TRANSPORT=http \
ORCHIDA_BASE_URL=https://api.orchidatax.com \
ORCHIDA_DATABASE_URL=postgresql+psycopg://user:pass@db/orchida \
ORCHIDA_ADMIN_TOKEN=<strong-secret> \
ORCHIDA_FERNET_KEY=<fernet-key> \
ORCHIDA_TLS_CERT=/etc/orchida/client.pem ORCHIDA_TLS_KEY=/etc/orchida/client.key \
python3 -m uvicorn connector.app:create_app --factory --host 0.0.0.0 --port 8000
```

### One-command deployment (Docker)

```bash
cp .env.example .env                       # set a strong ORCHIDA_ADMIN_TOKEN
docker compose up -d                       # connector + PostgreSQL + Redis
docker compose --profile rabbitmq up -d    # RabbitMQ broker (set ORCHIDA_BROKER=rabbitmq)
docker compose --profile odoo up -d        # also run Odoo 17 with the addon mounted
```

Install `odoo_addon/orchida_connector` in Odoo 17, then set **Settings → Accounting →
Orchida e-Invoicing Connector**: connector URL, company integration key, company code and
webhook secret. Posted invoices/credit notes flow automatically; status appears on each
invoice; supplier invoices arrive as draft vendor bills. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full API reference, broker scaling
and security notes.

## Roadmap — now implemented ✅

All six scheduled items from the spec are live in this release:

| Feature | Where |
|---|---|
| **Batch processing + horizontal scaling** | `POST /api/v1/documents/batch`, Batches view, `scripts/worker.py` (add worker nodes sharing the DB; atomic job claiming) |
| **Live tax engines** | `connector/tax_engines.py` — per-authority breakdowns, `POST /api/v1/tax/calculate`, remote engine hook (`ORCHIDA_TAX_ENGINE_URL`) with local fallback |
| **Exportable tax reports** | Reports view + `GET /api/v1/reports/tax?format=csv\|json` — authority columns per country, credit-note signs, totals row, Excel-friendly Arabic CSV |
| **Per-country setup wizard** | Companies → "Add company": 3-step wizard with prebuilt templates (EG/AE/SA/MA/OM), issues API key + webhook secret once |
| **Multi-channel notifications** | In-app bell + email (SMTP) + SMS (HTTP provider); triggers: rejection, DLQ, certificate expiry (24h dedup), batch completion; demo outbox viewer |
| **Flexible validation rules** | Mapping & validation view → rules tab: enable/disable per rule, thresholds, per-document-type overrides (`PUT /api/v1/companies/{id}/validation`) |

Production notification delivery: set `ORCHIDA_SMTP_HOST/PORT/USER/PASSWORD/FROM` and
`ORCHIDA_SMS_PROVIDER_URL/TOKEN`; without them, messages are logged to the outbox (demo).

## Production hardening ✅

| Feature | Where |
|---|---|
| **Redis & RabbitMQ brokers** | `ORCHIDA_BROKER=redis\|rabbitmq` — reliable dispatch, delayed retries, crash recovery; DB stays the durable ledger (`connector/brokers.py`). Redis via ZSET, RabbitMQ via TTL/dead-letter + manual ack |
| **One-command deployment** | `Dockerfile` + `docker-compose.yml` (connector + PostgreSQL + Redis, optional RabbitMQ & Odoo 17) + `.env.example`; CI runs the suite on Python 3.10–3.12 |
| **Idempotent posting hook** | Re-posting the same Odoo move returns `200 {duplicate:true}` — no duplicate records; a rejected/DLQ replay auto-resends the same document |
| **Partner fix & resend** | Dashboard → Partner profiles: edit tax ID/type, then one click resends all that partner's DLQ documents (`PUT /partners/…`, `POST …/fix-resend`) |
| **PDF invoice export** | Document drawer → Download PDF; `GET /api/v1/documents/{id}/pdf` — shaped Arabic, QR, signature block (fpdf2 + DejaVu) |
| **Prometheus metrics** | `GET /api/v1/metrics` — document states, queue depth, DLQ size, unread alerts, uptime |
| **Legal archive export/verify** | `scripts/archive_export.py` — decrypt + verify every ECDSA signature, tar.gz + manifest (7-year retention); `--verify-only` exits 1 on any invalid envelope |

## Verified on a real Odoo 17 server ✅

The addon is not just syntax-checked — it is installed and exercised on a **real
Odoo 17** instance (embedded PostgreSQL via `pgserver`, Odoo 17.0 source). All three
production flows pass end-to-end and are reproducible via `scripts/odoo_e2e.py`:

1. **Outbound** — post a customer invoice in Odoo → addon auto-submits → connector
   accepts → signed PDF is fetched back and attached to the invoice inside Odoo.
2. **Webhook** — a signed HMAC status webhook updates the invoice's sync state; a bad
   signature is rejected (401); a rejection schedules an in-app activity.
3. **Vendor bill** — an inbound supplier bill becomes a draft `in_invoice` via JSON-RPC,
   with the partner created/reused by VAT, the original JSON attached, and state written back.

This surfaced and fixed four real Odoo 17 / httpx compatibility bugs (mTLS `cert=`
wiring, the settings xpath, the `display_type='product'` line filter, and JSON-RPC
kwargs separation + `create()` list unwrap). See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) §7.1 and [`docs/REVIEW.md`](docs/REVIEW.md) §10.

---
© Orchida Soft — powered by Orchida Tax. Built from the official product specification.
