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
- محرك تعيين: وحدات القياس ← UnitCodes قياسية (EA/KGM/…)، الفئات الضريبية، طرق الدفع — قابل للتخصيص لكل شركة.
- بنية مهائئات (Adapter Framework): مصر JSON، الخليج والمغرب UBL 2.1 XML — إضافة دولة دون مساس بالكود الأساسي.
- إعادة محاولة بأسّية (Exponential Backoff)، قوائم رسائل ميتة (DLQ) بسبب الرفض الدقيق، إعادة إرسال انتقائي دون تكرار السجلات.
- سجل تدقيق شامل (كل تحديث ومَن قام به)، أرشفة قانونية مشفّرة موقّعة (ECDSA P-256).
- عزل تام بين الشركات، صلاحيات RBAC، مفاتيح API مع تدوير، توقيع HMAC للـ Webhooks مع حماية من إعادة التشغيل.
- OAuth2 (client credentials) + دعم mTLS في النقل الإنتاجي.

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
- Run tests: `python3 -m pytest tests/ -q` (56 tests).

## What's inside

| Path | Purpose |
|---|---|
| `connector/` | The connector service (FastAPI + SQLAlchemy + durable queue + workers) |
| `connector/adapters/` | Adapter framework: `eta_eg` (JSON), `zatca_sa`, `fta_ae`, `dgi_ma`, `ota_om` (UBL 2.1 XML) |
| `connector/web/` | Bilingual operational dashboard (no build step) |
| `odoo_addon/orchida_connector/` | Odoo 17 addon: posting hook, sync fields, webhook receiver, views, RBAC |
| `tests/` | 56 tests: state machine, validation, mapping, retry/DLQ, webhooks, adapters, security, isolation, API |
| `docs/ARCHITECTURE.md` | Architecture, production deployment (Redis/RabbitMQ, mTLS, OAuth2), API reference |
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
  HMAC-SHA256 signed with a per-company secret and a timestamp window (replay protection).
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

Install `odoo_addon/orchida_connector` in Odoo 17, then set **Settings → Accounting →
Orchida e-Invoicing Connector**: connector URL, company integration key, company code and
webhook secret. Posted invoices/credit notes flow automatically; status appears on each
invoice; supplier invoices arrive as draft vendor bills. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full API reference, broker scaling
and security notes.

## Roadmap (per spec — scheduled)

Batch processing & horizontal worker scaling · live tax-engine integration · exportable tax
reports · per-country setup wizards · multi-channel notifications (SMS/email/in-app) ·
flexible per-invoice-type validation rules. (In-app certificate-expiry alerts and
configurable validation overrides are already active.)

---
© Orchida Soft — powered by Orchida Tax. Built from the official product specification.
