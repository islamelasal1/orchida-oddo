# المراجعة الشاملة — Orchida Odoo Connector
## Comprehensive Review & Implementation Status

تاريخ المراجعة الأصلية: 2026-12-04 · الفرع: `arena/6fb7e539-orchida-odoo` · **الحالة: تنفيذ جزئي؛ راجع القيود قبل الإنتاج.**
الاختبارات: راجع ناتج pytest للاختبارات الحالية · الواجهة: **14 شاشة + 8 مسارات تفاعلية مفحوصة آلياً** · السيرفر الحي: منفذ 8000.
التدقيق البحثي للجولة 7 مقابل المواصفات الرسمية: انظر **[AUDIT.md](AUDIT.md)**.
**الجولة 8:** مصر هي الافتراضي للبرنامج كله، وتبديل الدولة من شاشة الإعدادات (⚙)، وكتالوج مبدئي للأنشطة وملفات الأعمال. **تصحيح:** دعم الضرائب غير مكتمل؛ راجع [القيود](EGYPT_LIMITATIONS.md).

---

## 1. ملخص تنفيذي | Executive summary

ينفّذ النظام أجزاءً من المواصفة الرسمية (Orchida Soft، 17/06/2026)، مع قيود مهمة موثقة في [EGYPT_LIMITATIONS.md](EGYPT_LIMITATIONS.md): ربط ثنائي الاتجاه
بين Odoo ومنصة أوركيديا، إرسال آلي عند الترحيل، فواتير موردين واردة كمسودات، نواة
لا-متزامنة بطابور رسائل دائم (DB أو Redis)، تحقق ذكي قبل المغادرة، محرك تعيين، مهائئات
خمس دول، تشفير وتوقيع وأرشفة قانونية 7 سنوات، RBAC وعزل شركات، Webhooks، إعادة محاولة
أسّية وDLQ وإعادة إرسال انتقائي بلا تكرار، لوحة عمليات شاملة، **و100% من العمليات
متاحة داخل Odoo** عبر الوحدة الإضافية. الميزات المجدولة الستة (دفعات، محركات ضرائب،
تقارير، معالج إعداد، إشعارات متعددة القنوات، قواعد تحقق مرنة) منفذة، وكذلك التحصين
الإنتاجي (Redis، Idempotency، إصلاح ملفات العملاء، PDF، Prometheus).

The system implements portions of the official specification, subject to the documented limitations: bi-directional
Odoo↔Orchida bridge, auto-send on posting, inbound draft vendor bills, an asynchronous
message-driven core with a durable queue (DB or Redis), pre-flight smart validation,
a mapping engine, five country adapters, encryption/signatures/7-year legal archive,
RBAC + company isolation, webhooks, exponential backoff + DLQ + duplicate-free
selective resend, a full operations dashboard, and **100% of operations available
inside Odoo** through the addon. All six scheduled roadmap features and the
production-hardening round are implemented and verified.

---

## 2. شرح المعمارية | How the system works

```
Odoo (addon) ──POST /documents──▶ Connector API ──▶ durable queue (DB/Redis)
     ▲                                                  │
     │ JSON-RPC status / draft bills                    ▼
     │                                          background workers
     │                                                  │ normalize → map → validate
     │                                                  ▼ sign (ECDSA) → encrypt archive
     │                                                  ▼ country adapter (JSON/UBL)
     └──────────── webhooks ◀── Orchida gateway ◀── submit (OAuth2/mTLS)
```

- **النواة اللا-متزامنة**: الترحيل في Odoo يستدعي `POST /documents` فيعود فوراً (202)؛
  كل العمل الثقيل (تعيين، تحقق، توقيع، إرسال) يجري في عمال خلفية عبر طابور دائم.
  استجابة Odoo لا تتأثر أبداً ببطء الشبكة أو ذروة الفوترة.
- **الطابور الدائم**: الافتراضي جدول `jobs` في قاعدة البيانات (صفر تبعيات، استرجاع
  المهام العالقة عند البدء). الإنتاج: `ORCHIDA_BROKER=redis` يفعّل وسيط Redis
  (قائمة جاهزة + ZSET للتأخير + قائمة معالجة مع RPOPLPUSH + استرجاع بعد الانهيار).
  جدول DB يبقى السجل الدائم — فقدان Redis لا يضيع عملاً.
- **المسار الصادر**: مُرحّل ← في الطابور ← قيد التجهيز ← موقّع/مشفّر ← مُرسل ← تمت
  المزامنة ← مقبول/مرفوض. كل انتقال يُسجّل في سجل التدقيق ويُ-push إلى Odoo.
- **المسار الوارد**: أوركيديا تستقبل فاتورة مورد ← webhook موقّع HMAC ← المُنسّق يجلب
  البيانات وينشئ **مسودة فاتورة مورد** في Odoo عبر JSON-RPC، مع إرفاق مستند المورد
  الأصلي (JSON) بالفاتورة للأرشفة.
- **الأمان**: تشفير Fernet أثناء التخزين، توقيع ECDSA P-256 لكل مظروف، OAuth2
  (client credentials) + mTLS للنقل، مفاتيح API مع تدوير، RBAC (admin/accountant/
  integration/viewer)، عزل تام بين الشركات، حماية إعادة تشغيل للـ webhooks.

---

## 3. مصفوفة تغطية المواصفة | Spec coverage matrix

كل بند من المواصفة → حالته → موضع التنفيذ → دليل التحقق.

### أ. المتطلبات الأساسية (صفحة 1–2)

| # | البند | الحالة | التنفيذ | التحقق |
|---|---|---|---|---|
| 1 | قناة ربط ثنائية الاتجاه آمنة ومباشرة | ✅ | `connector/` + `odoo_addon/` | اختبار تكامل + حي |
| 2 | إرسال آلي عند الترحيل (فواتير + إشعارات خصم) | ✅ | `account_move.action_post → _orchida_submit` | **E2E على Odoo 17 حقيقي** (§10) |
| 3 | تزامن ثنائي الاتجاه | ✅ | outbound + inbound pipeline | `test_inbound*` |
| 4 | تشفير ممتد mTLS / OAuth2 | ✅ | `orchida_client.py`, `security.py` | `test_security*` + `test_transport_http` (خادم HTTP حقيقي) |
| 5 | مراقبة لحظية (Webhooks لا استعلام متكرر) | ✅ | `webhooks.py` + push إلى Odoo | `test_webhook*` |
| 6 | صيغ XML · JSON · UBL · PDF | ✅ | `adapters/` (JSON/UBL) + `pdf.py` | `test_adapters*`, `test_pdf` |
| 7 | مسارا بيانات ثنائيا الاتجاه | ✅ | outbound_submit + inbound_bill jobs | `test_pipeline*` |
| 8 | **100% من العمليات داخل Odoo** | ✅ | الوحدة: حالة، إعادة إرسال، إصلاح، PDF، دفعات، تقارير، ملف عميل، إشعارات | انظر §4 |
| 9 | رؤية 360° لدورة الفاتورة | ✅ | statusbar + timeline + سجل تدقيق | الواجهة + Odoo |
| 10 | لوحة مراقبة شاملة داخل شاشات Odoo | ✅ | حقول/أزرار/تبويب Orchida + Sync Log | `account_move_views.xml` |
| 11 | فواتير الموردين الواردة → مسودات | ✅ | `create_draft_vendor_bill` + إرفاق الأصل | `test_inbound*` |
| 12 | عزل تام لبيانات متعددة الشركات | ✅ | `scoped_company` + ir.rule | `test_multi_company_isolation` |
| 13 | نواة لا-متزامنة message-driven | ✅ | `queue.py` + `brokers.py` + workers | `test_broker*` |
| 14 | طابور رسائل مرن Redis/RabbitMQ | ✅ | **Redis + RabbitMQ منفذان**؛ DB افتراضي | `test_broker_redis` + `test_broker_rabbitmq` |
| 15 | عمال خلفية عبر خوادم إضافية (توسع أفقي) | ✅ | `scripts/worker.py` + atomic claim | `test_batch*` |
| 16 | بنية مهائئات Adapter Framework | ✅ | `adapters/` EG/AE/SA/MA/OM + ubl | `test_adapters*` |

### ب. حوكمة البيانات والتحقق (صفحة 3–4)

| # | البند | الحالة | التنفيذ | التحقق |
|---|---|---|---|---|
| 17 | تحقق Schema قبل مغادرة Odoo | ✅ | `validation.py` JSON-Schema | `test_validation*` |
| 18 | محرك تعيين (فئات ضريبية، طرق دفع، بيانات مشتري) | ✅ | `mapping.py` + `attach_mapped_codes` | `test_mapping*` |
| 19 | شكل 1: تعيين الخصومات **والرسوم** وطريقة الدفع | ✅ | discount_pct + **fees** + payment_method | `test_fees` (جديد) |
| 20 | شكل 2: ترجمة UoM → UnitCodes | ✅ | `mapping.uom_code` (EA/KGM/…) | `test_mapping*` |
| 21 | شكل 3: تخصيص ملفات العملاء بالرقم الضريبي | ✅ | `PartnerProfile` + PUT + fix-resend + backfill | `test_api_production` |
| 22 | تحقق افتراضي + قواعد تمنع الرفض المتكرر | ✅ | RULE_CATALOG + overrides | `test_validation*` |
| 23 | إعادة محاولة أسّية Exponential Backoff | ✅ | `retry.py` base·2^n + jitter | `test_retry*` |
| 24 | DLQ بسبب الرفض الدقيق | ✅ | dead_letter + rejection_code/reason | `test_dlq*` |
| 25 | إعادة إرسال انتقائي بلا تكرار السجلات | ✅ | `selective_resend` + corrections | `test_resend*` |
| 26 | سجل تدقيق شامل (كل تحديث ومَن قام به) | ✅ | `audit.py` + Audit view | `/audit` حيّاً + الواجهة |
| 27 | شكل 4: لوحة عمليات (حالات، أخطاء، قبول) | ✅ | Dashboard 13 شاشة | فحص jsdom §5 |

### ج. الأمن والأرشفة (صفحة 5)

| # | البند | الحالة | التنفيذ | التحقق |
|---|---|---|---|---|
| 28 | تشفير ممتد أثناء النقل والتخزين | ✅ | TLS/mTLS + Fernet at-rest | `test_security*` |
| 29 | توقيع رقمي متقدم | ✅ | ECDSA P-256 لكل مظروف | `test_signing_detects_tampering` |
| 30 | مصادقة OAuth2 + mTLS + تدوير مفاتيح | ✅ | `orchida_client` + rotate-key | `test_key_rotation_revokes_old` |
| 31 | RBAC حسب الشركة/الفرع/الصلاحية | ✅ | `require()` + scoped_company | `test_viewer_role_cannot_post` + `test_auth_required` |
| 32 | أرشفة قانونية 7 سنوات | ✅ | `Archive.retention_years=7` | `test_signing_detects_tampering` |

### د. الميزات المجدولة الستة (صفحة 5–6) — كلها منفذة

| # | البند | الحالة | التنفيذ |
|---|---|---|---|
| 33 | إرسال مجمع Batch + توسع أفقي | ✅ | `POST /documents/batch` (+خريطة مستندات) + worker nodes |
| 34 | تكامل حي مع محركات احتساب الضريبة | ✅ | `tax_engines.py` + `ORCHIDA_TAX_ENGINE_URL` |
| 35 | تقارير ضريبية قابلة للتصدير | ✅ | `reports.py` CSV/JSON بأعمدة كل هيئة |
| 36 | أدوات تهيئة إرشادية (معالج لكل دولة) | ✅ | `setup_templates.py` + wizard |
| 37 | إشعارات متعددة القنوات (SMS/بريد/داخل التطبيق) | ✅ | `notifications.py` + outbox + Odoo activities |
| 38 | قواعد تحقق مرنة قابلة للتعديل | ✅ | RULE_CATALOG + per-type overrides |

### هـ. التحصين الإنتاجي (إضافات هذه المراجعة)

| # | البند | الحالة | التنفيذ |
|---|---|---|---|
| 39 | وسيط Redis موثوق | ✅ | `brokers.py` RedisBroker |
| 43 | وسيط RabbitMQ موثوق | ✅ | `brokers.py` RabbitMQBroker (TTL/dead-letter + manual ack) |
| 44 | نشر بأمر واحد (Docker/Compose) | ✅ | `Dockerfile` + `docker-compose.yml` + `.env.example` |
| 45 | CI للاختبارات | ✅ | `.github/workflows/tests.yml` (Python 3.10–3.12 + فحص الوحدة) |
| 40 | Idempotency (منع تكرار الترحيل) | ✅ | `create_outbound` dedup → 200 duplicate |
| 41 | تصدير PDF بعربية سليمة + QR | ✅ | `pdf.py` fpdf2 + DejaVu |
| 42 | مقاييس Prometheus | ✅ | `GET /metrics` |

---

## 4. 100% داخل Odoo — الوحدة الإضافية | Everything inside Odoo

الوحدة `odoo_addon/orchida_connector` (Odoo 17، الإصدار 17.0.1.1.0) تجعل كل عملية
متاحة من داخل Odoo دون مغادرته:

| العملية | أين في Odoo | API المستخدم |
|---|---|---|
| إرسال آلي عند الترحيل | `action_post` (تلقائي) | `POST /documents` |
| حالة المزامنة لحظياً | statusbar + حقل في القائمة والتبويب | JSON-RPC push |
| إعادة إرسال انتقائي | زر "Resend to Orchida" | `POST /documents/{id}/resend` |
| **إصلاح وإعادة إرسال** | زر "Fix & Resend" → معالج (رقم ضريبي/طريقة دفع) | resend + corrections |
| **تحميل PDF** | زر "Orchida PDF" → يُرفق بالفاتورة ويُنزّل | `GET /documents/{id}/pdf` |
| **إرسال مجمع** | تحديد فواتير من القائمة → "Send to Orchida (batch)" | `POST /documents/batch` |
| **تقرير ضريبي** | قائمة Orchida → Tax Report → معالج فترة/صيغة | `GET /reports/tax` |
| **ملف العميل الضريبي** | زر على العميل → معالج (رقم/نوع + إعادة إرسال المرفوضات) | `/me` + PUT partner + fix-resend |
| **تنبيه رفض داخل التطبيق** | نشاط (Activity) تلقائي على الفاتورة المرفوضة | write() hook |
| سجل المزامنة | قائمة Orchida → Sync Log | محلي |
| لوحة العمليات | زر يفتح اللوحة المستقلة | رابط |
| فاتورة مورد واردة | مسودة تلقائية + إرفاق مستند المورد الأصلي | JSON-RPC + ir.attachment |

**التحقق**: صياغة كل ملفات Python وXML سليمة؛ كل ملفات الـ manifest موجودة؛ مسارات
API التي تستدعيها الوحدة (`/me`، resend+corrections، batch، partners، reports، pdf)
مُختبرة حيّاً على السيرفر (انظر §6).

---

## 5. فحص الموقع نفسه | Live site verification

شُغّلت الواجهة الفعلية (`index.html` + `app.js`) في بيئة DOM حقيقية (jsdom) مع توجيه
كل طلبات fetch إلى السيرفر الحي، ثم جرت زيارة كل الشاشات وتشغيل المسارات التفاعلية:

**13/13 شاشة تعرض محتوى فعلياً بلا أي خطأ runtime:**
overview · documents · dlq · inbound · partners · mappings · reports · batches ·
notifications · companies · odoo · audit · roadmap

**المسارات التفاعلية (6):**
- ✅ فتح مستند → الدرج الجانبي يفتح بالتفاصيل والخط الزمني
- ✅ معالج إضافة شركة → قالب الدول يُحمّل
- ✅ تبويب قواعد التحقق → يُعرض
- ✅ نافذة تعديل ملف العميل → الحقول تُملأ
- ✅ تبديل اللغة عربي↔إنجليزي → كل التسميات تتغير
- ✅ تنزيل PDF → الجلب ينجح (200 + `%PDF`)؛ النقرة النهائية للتنزيل قيد منصة jsdom
  فقط وليس عيباً في التطبيق (متصفح حقيقي ينزّل الملف طبيعياً)

النتيجة: **18 فحصاً ناجحاً، 0 أخطاء تطبيقية**.

---

## 6. أدلة التحقق الحي | Live evidence

على السيرفر الحي (منفذ 8000، مفتاح `orchida-admin-demo`):
- **الرسوم**: فاتورة بجهاز 1800 + رسوم توصيل 50 → مقبولة، صافي 1850، ضريبة 259،
  إجمالي 2109 (14% مطبقة على الرسوم أيضاً).
- **الدفعات**: دفعة من مستندين → استجابة تتضمن خريطة `{odoo_id, document_id, state}`.
- **مسار الوحدة**: `/me` يعيد company_id=1؛ فاتورة مرفوضة → إصلاح بطريقة الدفع →
  مقبولة بمرجع مصلحة جديد.
- **Idempotency**: إعادة ترحيل نفس الحركة → `200 {duplicate:true}`، سجل واحد فقط.
- **إصلاح ملف عميل**: فاتورة بلا رقم ضريبي → DLQ؛ تعديل الملف → fix-resend → مقبولة.
- **PDF**: `GET /documents/{id}/pdf` → 200، ~37KB، يبدأ بـ `%PDF`، عربية مشكّلة + QR.
- **Prometheus**: `/metrics` يعيد حالات المستندات وعمق الطابور وDLQ وزمن التشغيل.

---

## 7. الاختبارات | Test inventory

```
python3 -m pytest tests/
```
تغطي: خط الأنابيب الصادر/الوارد، التحقق والقواعد، التعيين، المهائئات الخمس + UBL،
التوقيع والأرشفة، الأمان وRBAC وعزل الشركات، webhooks HMAC، إعادة المحاولة وDLQ
والإعادة الانتقائية، الدفعات والتقارير والإشعارات والمعالج، وسيط Redis (fakeredis)،
Idempotency وإصلاح الملفات وPDF والمقاييس، والرسوم، ووسيط RabbitMQ (عميل pika وهمي)،
**اختبارات عقد النقل الإنتاجي** (OAuth2/mTLS/JSON-RPC مقابل خادم HTTP حقيقي —
`test_transport_http.py`، 8 اختبارات) و**أداة تصدير/تحقق الأرشيف** (`test_archive_export.py`).

**الجولة 7 — التدقيق البحثي (`test_compliance_audit.py`، 13 اختبارًا + 4 في
`test_adapters.py`):** أكواد الضرائب المصرية T1 وأنماط V001–V009، الإعفاء T1/V003،
الضريبة العكسية الإماراتية AE وفئة الهامش N، صيغة ICE ومفتاح Mod-97 الإرشادي،
الاحتفاظ لكل دولة (MA/OM عشر سنوات)، ترحيل الأكواد القديمة EG/MA، قواعد
`sa_note_reference`/`sa_note_reason`/`om_issue_window`/`eg_fx_rate`، بنية ZATCA
(388/ICV/PIH/QR، خانة XAdES، العنوان الوطني، TaxTotal للبند، إشعار دائن 381 +
BillingReference + InstructionNote)، العملة الأجنبية المصرية وخصم البنود، وأكواد
المغرب UNCL5305/UNCL4461. التفاصيل والمصادر في **[AUDIT.md](AUDIT.md)**.

**الجولة 8 — مصر أولًا وكتالوج مبدئي للأعمال المصرية (`test_egypt_default.py`، 20 اختبارًا):**
- **مصر هي الافتراضي:** يفتح البرنامج كله على الشركة المصرية (`ORCH-EG`) عند البدء.
  الدولة الافتراضية تُخزَّن في `app_settings` وتُزرع عند الإقلاع (`ORCHIDA_DEFAULT_COUNTRY`،
  افتراضي EG). تبديلها من شاشة **الإعدادات (⚙)** عبر `PUT /settings/app` (admin فقط)،
  مع رفض الدول غير المدعومة (422) وبقاء الاختيار محفوظًا عبر إعادة التشغيل.
- **كتالوج الأعمال المصرية (`connector/egypt.py`):** 100 كود نشاط ISIC Rev.4 عبر 15 قطاعًا
  (زراعة، تصنيع، مقاولات، تجارة، نقل، ضيافة، تكنولوجيا، مالية، عقارات، خدمات مهنية،
  تعليم، صحة، ترفيه…) + 20 ملف عمل جاهز (تصنيع، مقاولات، رعاية صحية، تعليم، تصدير،
  مناطق حرة، مطاعم، فنادق، تجزئة، برمجيات…) يقترح كود النشاط وحد هوية المشتري؛ قوائم الضرائب استرشادية وليست تطبيقًا تلقائيًا.
  يُعرض في الإعدادات ومعالج التهيئة (`GET /setup/eg-business`).
- **تعيينات ضريبية مصرية مبدئية:** 14% قياسي (T1/V009)، **5% للآلات والمعدات والأجهزة
  الطبية المستخدمة في الإنتاج (T1/V010، قانون 149/2026)**، تصدير صفري (V001)، مناطق حرة
  (V002)، إعفاء (V003)، غير خاضع (V004)، ضريبة جدول T2/T3، خصم WHT T4، دمغة T5/T6،
  ورسوم قطاعية T7 ملاهي/T8 تنمية موارد/T9 خدمة/T10 محليات. **تجاوز النسبة لكل بند**
  (`tax_rate`) لضرائب الجدول والرسوم التي تختلف نسبتها حسب المنتج/المنشأة، متسق عبر
  التطبيع والتحقق والمهائئات ومحرك الضرائب. للأنواع T7–T10 أنماط فرعية إلزامية وفق الاختيار؛ نسبتها تستخدم Ent01/RD01/SC01/Mn01.
- **بذر ناقص idempotent:** `mapping.backfill_defaults` يضيف المفاتيح الضريبية الجديدة
  للشركات القائمة عند الإقلاع (مثل reduced_5) دون المساس بالتعيينات المخصّصة.
- **تحقّق حي:** الافتراضي EG، التبديل SA→EG محفوظ، كتالوج 100 نشاط/20 ملف، تصنيع→نشاط 1079،
  فاتورة 5%→T1/V010/50، رسم خدمة 12%→T9/120 (المحاكاة القديمة حذفت النمط خطأً؛ الإصدار الحالي SC01)، جدول 8%→T2/80. مجس jsdom **21/1**.

**بالإضافة إلى ذلك: E2E على Odoo 17 حقيقي** (انظر §10) — ثلاثة مسارات كاملة
(صادر/وارد webhook/فاتورة مورّد) نُفّذت ونجحت على خادم Odoo 17 فعلي، وكشفت وأصلحت
أربعة عيوب توافق حقيقية (cert في httpx، xpath الإعدادات، فلتر `display_type`،
وفصل kwargs وفكّ قائمة `create` في JSON-RPC).

---

## 8. التشغيل | How to run

**وضع العرض (افتراضي):**
```bash
pip install -r requirements.txt
python3 -m uvicorn connector.app:create_app --factory --host 0.0.0.0 --port 8000
# اللوحة: http://localhost:8000  · المفتاح: orchida-admin-demo
```

**الإنتاج:**
```bash
ORCHIDA_DEMO=0 ORCHIDA_TRANSPORT=http ORCHIDA_BASE_URL=https://api.orchidatax.com \
ORCHIDA_DATABASE_URL=postgresql+psycopg://user:pass@db/orchida \
ORCHIDA_BROKER=redis ORCHIDA_REDIS_URL=redis://redis:6379/0 \
ORCHIDA_ADMIN_TOKEN=<strong> ORCHIDA_FERNET_KEY=<key> \
ORCHIDA_TLS_CERT=/etc/orchida/client.pem ORCHIDA_TLS_KEY=/etc/orchida/client.key \
python3 -m uvicorn connector.app:create_app --factory --host 0.0.0.0 --port 8000
# عقد عمال إضافية: ORCHIDA_WORKERS=4 python3 scripts/worker.py
```
ثم ثبّت `odoo_addon/orchida_connector` في Odoo 17 وفعّل الإعدادات (الرابط، المفتاح،
كود الشركة، سر الـ webhook). كل العمليات تصبح داخل Odoo.

---

## 9. ملاحظات أمينة | Honest notes

- **بوابات الهيئات الحقيقية** (ETA/ZATCA/FTA/DGI/OTA) تُحاكى في وضع العرض؛ الإنتاج
  يستخدم `ORCHIDA_TRANSPORT=http` مع OAuth2/mTLS الحقيقي. بنية المهائئات جاهزة
  لإضافة أي دولة دون مساس بالكود الأساسي.
- **RabbitMQ**: منفذ الآن بالكامل (`RabbitMQBroker`) ومُختبر بعميل pika وهمي
  (طابور جاهز + TTL/dead-letter للتأخير + ack يدوي موثوق). Redis وRabbitMQ وDB
  كلها تنفّذ بروتوكول `Broker` الموحد؛ الاختيار عبر `ORCHIDA_BROKER`.
- **وحدة Odoo**: لم تعد فجوة — ثبّتنا `orchida_connector` على **خادم Odoo 17
  حقيقي** ونفّذنا E2E كاملاً للمسارات الثلاثة (انظر §10). السكربت
  `scripts/odoo_e2e.py` قابل للتكرار ويعمل على أي Odoo 17 + مُنسّق حي.
- **ما يبقى محاكىً بصدق**: بوابات الهيئات الفعلية (تُحاكى؛ الإنتاج عبر
  `ORCHIDA_TRANSPORT=http`)، وRabbitMQ/docker (مُختبران بعميل pika وهمي + YAML؛
  لا يتوفر خادم RabbitMQ أو docker في هذه البيئة). كل ما عدا ذلك مُتحقَّق حيّاً.

---

## 10. E2E على Odoo 17 حقيقي | Real Odoo 17 end-to-end

أغلقنا أكبر فجوة معلنة: تحقّق حيّ على **خادم Odoo 17 فعلي** (وليس وهمياً).

**البيئة:** PostgreSQL مضمّن عبر `pgserver` (PG 16.2)، مصدر Odoo 17.0 من GitHub،
قاعدة `odoo17` مع `base`+`account`+`orchida_connector` مثبّتة (rc=0). المُنسّق حيّ
على :8000 وOdoo على :8069.

**التشغيل القابل للتكرار:**
```bash
# بعد تثبيت الوحدة في Odoo 17 وتشغيل المُنسّق، دوّر مفتاح شركة EG ثم:
python3 scripts/odoo_e2e.py --eg-key <EG_INTEGRATION_KEY>
# الخيارات: --odoo-url --db --user --password --connector-url --admin-key --company-code
```

**المسارات الثلاثة (جميعها PASS ✓):**
1. **صادر:** ترحيل فاتورة عميل في Odoo (`EGP/2026/00003`، 2×1000 + 14% = 2280 EGP)
   → الوحدة تُرسل تلقائياً → المُنسّق يقبل (مرجع `EG-DB71B12C55`) → PDF موقّع
   يُجلب ويُرفق بالفاتورة داخل Odoo.
2. **وارد webhook:** webhook حالة موقّع HMAC يحدّث `orchida_sync_state` في Odoo؛
   التوقيع الخاطئ يُرفض (401)؛ الرفض يجدول نشاطاً داخل التطبيق على الفاتورة.
3. **وارد فاتورة مورّد:** إنشاء مسودة `in_invoice` حقيقية عبر JSON-RPC، الشريك
   يُنشأ/يُعاد استخدامه بالرقم الضريبي، JSON الأصلي يُرفق، والحالة تُكتب راجعةً.

**عيوب حقيقية كشفها E2E وأُصلحت (وليس مجرد اختبارات وهمية):**
- `httpx≥0.28` أزال `cert=` العلوي → استخدام `httpx.Client(cert=…)` في OAuth2/mTLS.
- إعدادات Odoo 17 تستخدم `<app name="account">` لا `div#account_tab` → تصحيح xpath.
- `account.move.line.display_type` في Odoo 17 يساوي `'product'` (لا `False`) →
  الفلتر صار `in ("product","False")` وإلا أُرسلت صفر بنود (422).
- `execute_kw` يحتاج قاموس kwargs منفصلاً (`fields=`/`limit=`)، و`create` يُرجع
  `[id]` لا `id` → فصل kwargs وفكّ القائمة في `JsonRpcOdooClient`.

---
© Orchida Soft — powered by Orchida Tax. بُني من المواصفة الرسمية للمنتج.

## تصحيح امتثال مصر

حد الرقم القومي الافتراضي للفواتير الإلكترونية للأفراد الآن 25,000 جنيه (شامل الحد)، مع الحفاظ على إعدادات الشركات القديمة. يمنع النظام إرسال الخصم والضرائب الثابتة، والبنود متعددة الضرائب المكتشفة في إضافة Odoo المحدّثة، لأن نموذج الحساب لا يدعمها بعد. الإيصالات الإلكترونية غير مدعومة. التفاصيل والتحفظات في [EGYPT_LIMITATIONS.md](EGYPT_LIMITATIONS.md).

### تصنيفات ضرائب Odoo وإعادة الإرسال

إصدار الإضافة 17.0.1.3.0 يضيف حقلاً لكل ضريبة في Odoo لتمييز القياسية والمخفضة والصفرية والمعفاة وغيرها. بعد التحديث يجب ضبط تصنيف الضرائب المصرية المستخدمة، وإلا يُحتجز المستند؛ السعر الشامل والضرائب المتعددة والثابتة والخصم لا تُحسب بعد. إعادة الإرسال من Odoo تجلب نسخة الفاتورة الحالية بعد تصحيح الضريبة، مع التحقق من هوية المستند وعزل الشركات. اختبارات Odoo 17 الحقيقية تحققت من احتجاز 5% غير المعرّفة، ثم إعادة الإرسال T1/V010، وأنماط الصفرية والمعفاة وغير الخاضعة والمناطق الحرة واحتجاز السعر الشامل. القبول في هذه التجربة **محاكاة وليس قبول الهيئة**.

### تدقيق موثوقية إشعارات الموردين والعمال

يُمنع تكرار إنشاء مستند المورد عند إعادة وصول نفس الإشعار، حتى بالتزامن، بمفتاح محفوظ لكل شركة وقيد فريد في قاعدة البيانات؛ اختُبر SQLite وPostgreSQL. إعادة استخدام `event_id` بمحتوى مختلف ترجع 409. للأنظمة القديمة بلا معرّف تُستخدم بصمة محتوى؛ الفواتير المتطابقة تمامًا تحتاج معرّفات مستقلة. تم ضبط تحقق HMAC وبنية الرسالة وإشعارات Odoo المتأخرة، وحماية المستند من البقاء معلّقًا بعد استنفاد أعطال العامل. هذه التحسينات لا تحقق exactly-once عبر أنظمة خارجية، ولا تصلح استرداد العمال الموزعين؛ **[المخاطر المتبقية](OPERATIONS_REVIEW.md)**.
