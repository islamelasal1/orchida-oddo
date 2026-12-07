# التدقيق البحثي الشامل — Orchida Odoo Connector
# Research-Backed Compliance Audit — Orchida Odoo Connector

**الجولة 7 · بحث وتدقيق مفصّل مقابل المواصفات الرسمية للدول الخمس ومنصة أوركيديا**
**Round 7 · detailed research + audit against the five countries' official specifications and the Orchida platform**

> حالة: مكتملة · الاختبارات: **126 ناجحًا** · تحقّق حي على المُنسّق (EG/SA/MA) + Odoo 17
> Status: complete · Tests: **126 passing** · live verification on the connector (EG/SA/MA) + Odoo 17

---

## 1. الملخص التنفيذي | Executive summary

**عربي:** أجرينا بحثًا معمّقًا في المصادر الرسمية للفوترة الإلكترونية في مصر (ETA)
والسعودية (ZATCA) والإمارات (FTA PINT AE) والمغرب (DGI) وعُمان (OTA)، وقارنّا كل
مهائئ ومسار في المُنسّق بما ورد فعليًا في تلك المواصفات. كشف التدقيق **عيوبًا حقيقية**
في دقة المهائئات (لا في البنية العامة) وأصلحناها جميعًا، مع ترحيل للشركات القائمة،
وتحقق حي على المُنسّق. البنية العامة (نواة لا-متزامنة، طابور دائم، DLQ، توقيع/أرشفة،
OAuth2/mTLS، RBAC، عزل الشركات، webhooks) **مطابقة** لما تصفه منصة أوركيديا الفعلية.

**English:** We researched the official e-invoicing specifications of Egypt (ETA),
Saudi Arabia (ZATCA), UAE (FTA PINT AE), Morocco (DGI) and Oman (OTA), and audited
every adapter and path against what those specifications actually require. The audit
found **real accuracy bugs** in the adapters (not in the overall architecture) and
fixed all of them, with a migration for existing companies and live verification.
The overall architecture (async core, durable queue, DLQ, signing/archive,
OAuth2/mTLS, RBAC, company isolation, webhooks) **matches** what the real Orchida
platform describes.

---

## 2. المنهجية والمصادر | Methodology & sources

قارنّا الكود بالمصادر الأولية التالية (تم جلبها والتحقق منها في هذه الجولة):

| الدولة/الجهة | المصدر الأولي | ما تحقّقنا منه |
|---|---|---|
| مصر ETA | `sdk.invoicing.eta.gov.eg/documents/invoice-v1-0/` + `/codes/tax-types/` | بنية المستند، `unitType`، أكواد الضرائب T1–T20 والأنماط V001–V010 |
| السعودية ZATCA | مواصفة Phase 2 (UBL 2.1، BR-KSA-26/61، QR TLV) | 388 + name، UUID/ICV/PIH، سلسلة البصمة، الختم التشفيري |
| الإمارات FTA | قاموس بيانات PINT AE (MoF) + BR-AE-01/02 | CustomizationID/ProfileID، scheme 0235، فئات S/Z/E/AE/O/N |
| المغرب DGI | المادة 145/211 CGI، ICE (15 رقمًا، Mod-97) | ICE إلزامي للطرفين، احتفاظ 10 سنوات، نموذج clearance |
| عُمان OTA | القرار 189/2026، PINT OM | XML/UBL 2.1، UUID، QR لـ B2C، احتفاظ 10 سنوات |
| أوركيديا | `orchidatax.com/countries-compliance/` + `/erp-integrations/` | Odoo 15–18 عبر XML-RPC/JSON-RPC، OAuth2+mTLS، AES-256، طابور/DLQ/idempotency |

**ملاحظة أمانة:** أرقام التواريخ والغرامات في المصادر إرشادية وتتغيّر؛ نعتمد البنية
الفنية (الحقول والأكواد) لا التواريخ الملزمة التي تصدرها الجهات لاحقًا.

---

## 3. التدقيق حسب الدولة | Per-country audit

### 3.1 مصر — ETA (الفاتورة الإلكترونية JSON)

**ما تتطلبه المواصفة الرسمية:**
- حقل وحدة القياس في البند هو **`unitType`** (كود UN/ECE Rec 20)، وليس `unitCode`.
- نوع الضريبة **T1** هو ضريبة القيمة المضافة، ويحمل الحالات المعفاة/الصفرية/غير
  الخاضعة/المناطق الحرة عبر **أنماط فرعية (subType)**: V009 (سلع عامة/القياسي 14%)،
  V001 (تصدير)، V002 (مناطق حرة)، V003 (معفى)، V004 (غير خاضع).
- **T4 = الخصم تحت حساب الضريبة (WHT)**، **T5/T6 = ضريبة الدمغة** — وليست أكواد إعفاء.
- عنوان المُصدِر/المستقبل **بنية متداخلة** (branchID، country، governate، street...).
- `totalSalesAmount` = مجموع إجماليات البنود **قبل الخصم**؛ `netAmount` = بعده.
- `documentType` = "I"/"C"/"D" (كما في واجهة الإنتاج)، و`internalID` (بحروف كبيرة).
- التوقيع **CAdES-BES** بشهادة RSA على رمز USB — تنفّذه أوركيديا (انظر §5).

**العيوب التي كانت وأُصلحت:**
| العيب | قبل | بعد |
|---|---|---|
| حقل الوحدة | `unitCode` | **`unitType`** ✓ |
| النمط الفرعي للقياسي | `V001` (تصدير!) | **`V009`** ✓ |
| كود الإعفاء | `exempt→T6` | **`T1` + subType V003** ✓ |
| كود غير الخاضع | `non_taxable→T4` | **`T1` + V004** ✓ |
| كود المناطق الحرة | `free_zone→T5` | **`T1` + V002** ✓ |
| كود الصفري | `zero→Z1` (غير موجود) | **`T1` + V001** ✓ |
| عنوان المُصدِر | حقول مسطّحة + `activityCode` خاطئ | **بنية `address` من حقول الشركة** ✓ |
| إجمالي المبيعات | = الصافي (خطأ) | **= الإجمالي قبل الخصم** ✓ |
| حقل شروط الدفع | `term` | **`terms`** ✓ |
| سعر الصرف الأجنبي | `currencyExchangeRate=0` دائمًا | **`amountSold`+`amountEGP`+سعر الصرف** ✓ |
| إجمالي خصم البنود | `totalItemsDiscountAmount=0` | **= مجموع خصومات البنود** ✓ |
| أوزان التسليم | أصفار ثابتة | **من `gross_weight`/`net_weight`** ✓ |
| عنوان المستقبل | حقول فارغة | **من حقول العميل المهيكلة** ✓ |

**تحقّق حي:** مستند `AUDIT/EG/003` → مقبول، توقيع صالح، البند القياسي `unitType=EA`
و`subType=V009`، والبند المعفى `T1/V003`، `totalSalesAmount=2500` و`netAmount=2300`.
**قاعدة جديدة:** الفاتورة بالعملة الأجنبية تتطلب سعر صرف الجنيه (`eg_fx_rate`).

**توسيع النظام الضريبي (الجولة 8):** أُضيفت نسبة **5% للآلات والمعدات والأجهزة الطبية
المستخدمة في الإنتاج** (`reduced_5` → T1/**V010**، قانون 149/2026؛ V010 = "نسب ضريبة
أخرى")، والرسوم القطاعية T7 ملاهي/T8 تنمية موارد/T9 خدمة/T10 محليات (تُحدد نسبتها لكل
بند عبر `tax_rate` لأنّها تختلف حسب المنتج/المنشأة). ضريبة الجدول T2/T3 منفصلة عن القيمة
المضافة وغير قابلة للخصم؛ والمقاولات انتقلت من 5% جدول إلى 14% قياسي منذ 18 يوليو 2025
(قانون 157/2025). تصحيح: الأنواع T7–T10 لها أنماط فرعية، والنسبية منها Ent01/RD01/SC01/Mn01. المصدر: قانون القيمة المضافة
67/2016 وتعديلاته + قائمة أنواع الضرائب في ETA SDK.

### 3.2 السعودية — ZATCA Fatoora (UBL 2.1، المرحلة 2)

**ما تتطلبه المواصفة:**
- `InvoiceTypeCode` = **388** (فاتورة ضريبية) مع خاصية **`name`** بكود العملية
  السباعي: `0100000` (قياسي B2B) أو `0200000` (مبسّط B2C)؛ 381 إشعار خصم، 383 إشعار مدين.
- **UUID** لكل مستند، **ICV** (عدّاد تسلسلي) و**PIH** (بصمة الفاتورة السابقة) في
  `AdditionalDocumentReference`، و**QR** بترميز TLV (9 وسوم).
- بصمة أول فاتورة (PIH الافتراضي) ثابتة BR-KSA-26:
  `NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ==`
- ختم تشفيري ECDSA secp256k1 + XAdES، ومسارا Clearance (B2B) وReporting (B2C خلال 24س).
- الرقم الضريبي 15 رقمًا يبدأ وينتهي بـ 3.

**العيوب التي كانت وأُصلحت:**
| العيب | قبل | بعد |
|---|---|---|
| كود نوع الفاتورة | `380` (Peppol عام) | **`388` + `name="0100000"`** ✓ |
| UUID | غائب | **موجود** ✓ |
| IssueTime | غائب | **موجود** ✓ |
| ICV / PIH / QR | غائبة | **AdditionalDocumentReference كاملة** ✓ |
| PIH الأول | — | **ثابت BR-KSA-26 الصحيح** ✓ |
| B2C مبسّط | — | **`name="0200000"` تلقائيًا للمشتري الفرد** ✓ |
| خانة التوقيع XAdES | غائبة | **`UBLExtensions/UBLExtension` (ExtensionURI xades)** ✓ |
| العنوان الوطني للبائع | غائب | **مبنى/قطعة/حي/مدينة/رمز بريدي (KSA-3)** ✓ |
| العنوان الوطني للمشتري | غائب | **للفواتير القياسية B2B (BR-KSA-10)** ✓ |
| TaxTotal لكل بند | غائب | **موجود (متطلب ZATCA)** ✓ |
| تاريخ التوريد | غائب | **`InvoicePeriod` (StartDate/EndDate)** ✓ |
| إشعار دائن: المرجع | غائب | **`BillingReference` + UUID (BR-KSA-56)** ✓ |
| إشعار دائن: السبب | غائب | **`PaymentMeans/InstructionNote` + كود دفع 10 (KSA-10)** ✓ |
| ترتيب عناصر البند | AllowanceCharge بعد Price | **ترتيب UBL 2.1 + BaseAmount للخصم** ✓ |

**ما تنفّذه أوركيديا:** الختم التشفيري (CSID)، تجزئة C14N1.1، توقيع ECDSA، قيمة QR
النهائية، ومسار Clearance/Reporting. المُنسّق يُنتج البنية الجاهزة للتوقيع مع مدخلات
السلسلة (ICV/PIH) وخانة UBLExtensions التي يُدرج فيها التوقيع. هذا يطابق وصف المنتج
الفعلي («CSID generation, hashing, digital signature, QR embedding per ZATCA Phase 2 rules»).

**تحقّق حي:** فاتورة `AUDIT/SA/001` → مقبول، توقيع صالح، خانة XAdES موجودة، العنوان
الوطني (مبنى 2322، قطعة 2322، رمز 12333)، `InvoicePeriod`، TaxTotal للبند 270.00،
وBaseAmount للخصم 2000.00. إشعار `AUDIT/SA/CN001` → 381 + BillingReference (رقم+UUID)
+ PaymentMeansCode 10 + InstructionNote. إشعار بلا مرجع/سبب → **dead_letter** (لم يغادر
المُنسّق، attempts=0) مع رمزي `sa_note_reference` و`sa_note_reason` في حدث التدقيق.

### 3.3 الإمارات — FTA PINT AE (Peppol، النموذج خماسي الأركان)

**ما تتطلبه المواصفة:**
- `CustomizationID` = **`urn:peppol:pint:billing-1@ae-1`** (BR-AE-01)،
  `ProfileID` = **`urn:peppol:bis:billing`** (BR-AE-02).
- العنوان الإلكتروني للمشارك scheme **0235** + أول 10 أرقام من TRN.
- `TaxCurrencyCode` = **AED** دائمًا لإبلاغ الهيئة.
- فئات الضريبة: **S** (5%)، **Z** (0%)، **E** (معفى)، **AE** (عكسي)، **O** (خارج النطاق)،
  **N** (هامش الربح). لا QR في فاتورة الإمارات.
- TRN = 15 رقمًا يبدأ بـ 1. الإلزام: 1 يناير 2027 (≥50م درهم)، 1 يوليو 2027 (أقل)،
  1 أكتوبر 2027 (حكومي)؛ طوعي منذ 1 يوليو 2026.

**العيوب التي كانت وأُصلحت:**
| العيب | قبل | بعد |
|---|---|---|
| CustomizationID / ProfileID | غائبان | **القيمتان الرسميتان** ✓ |
| scheme المشارك | `TIN` عام | **EndpointID scheme 0235** ✓ |
| TaxCurrencyCode | غائب | **AED** ✓ |
| الضريبة العكسية | `RC` (خطأ) | **`AE`** ✓ |
| فئة هامش الربح | غائبة | **`N`** ✓ |

### 3.4 المغرب — DGI (UBL 2.1 / CII، نموذج clearance)

**ما تتطلبه المواصفة:**
- **ICE** (15 رقمًا: 9 مؤسسة + 4 فرع + 2 مفتاح) إلزامي للطرفين، بمفتاح Mod-97:
  `key = 97 − ((first13 × 100) mod 97)`. **IF** (8 أرقام) أيضًا مطلوب.
- احتفاظ قانوني **10 سنوات** (المادة 211 CGI).
- نموذج clearance عبر منصة SIMPL؛ المرسوم التطبيقي لم يُنشر بعد (سبتمبر 2026)، لذا
  الملف الوطني الدقيق قيد الصدور — نعتمد أساس EN 16931.

**العيوب/التحسينات التي أُصلحت:**
| العيب | قبل | بعد |
|---|---|---|
| معرّف الطرف | `TIN` عام | **scheme `ICE`** ✓ |
| نمط المعرّف | `^\d{7,8}$` (IF فقط) | **IF (8) أو ICE (15)** ✓ |
| مفتاح ICE | غائب | **دالة `ice_checksum_valid` (إرشادية)** ✓ |
| مدة الاحتفاظ | 7 سنوات | **10 سنوات** ✓ |
| أكواد الضريبة | `TVA20/TVA10/TVA0/EXON` محلية | **UNCL5305: S/Z/E/O** ✓ |
| أكواد الدفع | `01–05` محلية | **UNCL4461: 10/30/42/48/20** ✓ |

**قرار تدقيق مهم:** مفتاح Mod-97 **إرشادي لا رفضًا** — أرقام ICE الصادرة قبل 2011 قد
لا تتبعه وتبقى صالحة (تؤكّده مصادر متعددة). لذا نتحقق من الصيغة (15 رقمًا) إلزاميًا،
ونوفر فحص المفتاح كمعلومة لا كحاجز، تجنبًا لرفض أرقام حقيقية سليمة.

### 3.5 عُمان — OTA Fawtara (PINT OM، القرار 189/2026)

**ما تتطلبه المواصفة:**
- XML/UBL 2.1 وفق **PINT OM**، نموذج خماسي الأركان عبر ASP.
- **UUID** لكل فاتورة، **QR** للفواتير المبسّطة (B2C).
- ضريبة 5%/0%/معفى. الإلزام: 1 أبريل 2027 (>5م ر.ع.)، 1 أكتوبر 2027 (≤5م).
- احتفاظ **10 سنوات** (المنقول)، 15 (العقار).

**التحسينات:** CustomizationID بنمط PINT OM، ومدة احتفاظ **10 سنوات**، وقواعد إرشادية
معلنة (`pint_om_profile`، `issue_within_15_days`، `qr_for_simplified`، `asp_five_corner`).
البنية العامة UBL صحيحة؛ الختم/QR تنفّذه أوركيديا عبر ASP.
**قاعدة جديدة:** إذا حُدّد تاريخ التوريد، يجب إصدار الفاتورة خلال 15 يومًا (`om_issue_window`).

### 3.6 قواعد تحقق جديدة حسب الهيئة | New authority validation rules

أضاف محرك التحقق أربع قواعد قابلة للتعطيل لكل شركة (تظهر في تبويب التحقق باللوحة):
| القاعدة | الدولة | المنطق |
|---|---|---|
| `sa_note_reference` | SA | إشعار الدائن/المدين يجب أن يشير لرقم الفاتورة الأصلية (BR-KSA-56) |
| `sa_note_reason` | SA | سبب إصدار الإشعار مطلوب (KSA-10 / BR-KSA-17) |
| `om_issue_window` | OM | الإصدار خلال 15 يومًا من تاريخ التوريد |
| `eg_fx_rate` | EG | سعر صرف الجنيه مطلوب للفاتورة بالعملة الأجنبية |

فشل التحقق يوجّه المستند إلى **DLQ** (لا يغادر المُنسّق أبدًا، attempts=0) مع تسجيل
حدث `validation_failed` يحمل رموز المشاكل ورسائلها العربية/الإنجليزية.

### 3.7 ترحيل الأكواد القديمة للشركات القائمة | Legacy-code migration

`mapping.correct_legacy_codes` يعمل عند كل إقلاع (idempotent) ويصحّح صفوف التعيين
القديمة التي زُرعت قبل إصلاح الأكواد، دون المساس بالتعيينات المخصّصة:
- **EG:** non_taxable T4→T1، free_zone T5→T1، exempt T6→T1، zero Z1→T1.
- **AE:** reverse_charge RC→AE.
- **MA:** الضرائب TVA20/TVA10→S، TVA0→Z، EXON→E/O؛ الدفع 01–05→10/30/42/48/20.

هذا ضروري لأن `seed_defaults` يعمل عند التزويد فقط؛ فالشركات القائمة كانت تحتفظ
بالأكواد القديمة. تحقّق حي: بعد الترحيل أصبح الإعفاء المصري `T1/V003` بدل `T6`.

---

## 4. محاذاة منصة أوركيديا | Orchida platform alignment

بحثُنا في `orchidatax.com` يؤكّد أن البنية المنفّذة تطابق المنتج الفعلي:

| ما تصفه أوركيديا | ما نفّذناه |
|---|---|
| Odoo 15–18 عبر XML-RPC/JSON-RPC، account.move | وحدة Odoo 17 + عميل JSON-RPC (مُتحقّق حي) |
| OAuth2 + mTLS، AES-256 at rest، TLS 1.3 | `orchida_client` + Fernet + TLS (اختبارات عقد نقل) |
| طابور مرن + retry + dead-letter + idempotency | DB/Redis/RabbitMQ + backoff + DLQ + منع تكرار |
| clearance UUID + QR + رد الهيئة يُكتب راجعًا | submission_uuid + authority_ref + JSON-RPC write-back |
| سجل تدقيق غير قابل للتغيير + أرشفة | audit trail + أرشيف مشفّر موقّع ECDSA |
| مصر/Sعودية/الأردن حي؛ الإمارات/عُمان 2026 | مهائئات EG/SA/AE/MA/OM (الأردن خارج نطاق المواصفة) |

**الخلاصة:** المُنسّق هو طبقة ERP التي تصفها أوركيديا («تجلس بين ERP والهيئة»)،
والبنية والوعود الأمنية والتشغيلية متطابقة.

---

## 5. تقسيم المسؤولية | Division of responsibility

المُنسّق يُنتج **المظروف القانوني الصحيح** (الحقول والأكواد والبنية)، وأوركيديا تنفّذ
**التوقيع والتخليص** النهائي:

- **المُنسّق:** التطبيع، التعيين، التحقق، بنية ETA JSON / UBL 2.1 بالدول، التوقيع
  ECDSA للأرشفة المحلية، الطابور/DLQ، write-back إلى Odoo.
- **أوركيديا:** CAdES-BES (مصر)، CSID/ختم ECDSA secp256k1 + QR TLV + Clearance/Reporting
  (السعودية)، توجيه Peppol عبر ASP (الإمارات/عُمان)، clearance DGI (المغرب).

هذا التقسيم مطابق لوصف المنتج («sign, queue, and clear»)، ويبقي المفاتيح الحساسة
(رمز USB، CSID) لدى أوركيديا/المكلّف لا في المُنسّق.

---

## 6. حدود أمينة متبقية | Remaining honest limits

- **بوابات الهيئات الفعلية** تُحاكى في وضع العرض؛ الإنتاج عبر `ORCHIDA_TRANSPORT=http`
  مع OAuth2/mTLS الحقيقي. الختم التشفيري النهائي (CAdES/CSID/QR) لدى أوركيديا.
- **ZATCA ICV/PIH:** المُنسّق يحمل البنية ومدخلات السلسلة؛ العدّاد التسلسلي الصارم
  وسلسلة البصمة النهائية يديرها وحدة ZATCA لدى أوركيديا (حالة لكل EGS).
- **المغرب:** الملف الوطني الدقيق قيد صدور المرسوم؛ نعتمد EN 16931 + ICE، ونحدّث
  عند النشر. مفتاح ICE إرشادي لا رفضًا.
- **RabbitMQ/docker:** مُختبران بعميل pika وهمي + YAML؛ لا خادماهما في هذه البيئة.
- **العنوان الوطني:** حقول العنوان (شارع/مبنى/قطعة/حي/مدينة/محافظة/رمز بريدي) صارت
  تُجمع عبر معالج التهيئة و`POST /setup/company` وتُخزَّن على الشركة؛ إن تُركت فارغة
  تُصدر خانات محايدة (0000/N/A) يجب استبدالها بالعنوان المسجّل قبل الإنتاج.
- **ZATCA ICV/PIH:** المُنسّق يقبل تمرير `icv`/`pih`/`uuid`/`qr_tlv` من وحدة أوركيديا؛
  العدّاد التسلسلي الصارم وسلسلة البصمة النهائية تُدار لكل EGS لدى أوركيديا.

---

## 7. التحقق | Verification

- **الاختبارات:** **126 ناجحًا** (`python3 -m pytest`). الجديد في الجولة 7:
  `test_compliance_audit.py` (13: أكواد EG، أنماط V، ICE، احتفاظ، ترحيل EG/MA،
  قواعد SA/OM/EG) + `test_adapters.py` (13: منها ZATCA credit-note/XAdES/العنوان
  الوطني/TaxTotal للبند، ETA العملة الأجنبية/خصم البنود، MA أكواد UNCL).
- **حي على المُنسّق (EG):** `AUDIT/EG/003` → مقبول، توقيع صالح، `unitType=EA`،
  `V009`، الإعفاء `T1/V003`، الإجماليات قبل/بعد الخصم صحيحة.
- **حي على المُنسّق (SA):** `AUDIT/SA/001` → خانة XAdES + عنوان وطني + InvoicePeriod
  + TaxTotal للبند؛ `AUDIT/SA/CN001` → 381 + BillingReference + InstructionNote + دفع 10؛
  إشعار بلا مرجع/سبب → dead_letter (attempts=0) برمزي القاعدتين.
- **حي على المُنسّق (MA):** `AUDIT/MA/003` → مقبول، فئة S، دفع 30، احتفاظ 10، scheme ICE.
- **لوحة التحكم:** مجس jsdom **18/1** (الفشل الوحيد `flow:pdf-download` وهو قيد منصة
  jsdom لا خللًا؛ التنقّل غير مدعوم في jsdom). حقول العنوان الجديدة في المعالج سليمة.
- **حي على Odoo 17:** مسارات E2E الثلاثة (الجولة 6) ما زالت ناجحة عبر
  `scripts/odoo_e2e.py`.

---

## 8. المراجع | References

1. ETA Invoice v1.0 — https://sdk.invoicing.eta.gov.eg/documents/invoice-v1-0/
2. ETA Tax Types — https://sdk.invoicing.eta.gov.eg/codes/tax-types/
3. ZATCA Phase 2 (BR-KSA-26/61, ICV/PIH/QR) — https://www.adamantcode.com/blog/zatca-e-invoicing-phase-2-waves
4. ZATCA PIH genesis constant — https://zatcatools.com/docs/errors/br-ksa-26
5. UAE PINT AE (CustomizationID/ProfileID/0235) — https://osforbiz.com/peppol-pint-ae
6. UAE MoF eInvoicing data dictionary — https://mof.gov.ae/wp-content/uploads/2025/02/UAE-eInvoicing-Public-Consultation-document.pdf
7. Morocco DGI / ICE (Art. 145/211 CGI) — https://www.vatupdate.com/2026/07/02/briefing-document-podcast-e-invoicing-e-reporting-in-morocco/
8. Morocco ICE Mod-97 — https://box4.dev/en/morocco/ice-validator
9. Oman OTA Decision 189/2026 (PINT OM) — https://marosavat.com/vat-news/e-invoicing-oman
10. OrchidaTax Countries Compliance — https://orchidatax.com/countries-compliance/
11. OrchidaTax ERP Integrations — https://orchidatax.com/e-invoicing-integration-solutions/erp-integrations/
12. ZATCA KSA-10 / BR-KSA-56 (credit notes) — https://www.wafeq.com/en-sa/tax-and-reporting/how-to-handle-credit-notes-in-ksa-e-invoicing
13. GAZT/ZATCA Electronic Invoice Data Dictionary (KSA-3/4/10, BR-KSA-17) — https://istitlaa.ncc.gov.sa/ar/finance/zatca/electronicbilling/Documents/Electronic%20Invoice%20Data%20Dictionary.pdf
14. Fatoora Developer Community (PaymentMeansCode on credit notes) — https://zatca1.discourse.group/t/payment-means-type-code/5438

---
© Orchida Soft — powered by Orchida Tax. تدقيق بحثي مقابل المواصفات الرسمية.

## تصحيح لاحق مهم

ذُكر سابقاً أن T7–T10 بلا أنماط فرعية، وهذا خطأ. وفق [قائمة الهيئة](https://sdk.invoicing.eta.gov.eg/codes/tax-types/) الأنماط النسبية Ent01 وRD01 وSC01 وMn01 على الترتيب. صحّح المحوّل ذلك. قبول المحاكاة القديمة لا يعني قبول الهيئة. لم يكتمل دعم الضرائب المتعددة أو الثابتة أو الخصم، ولا الإيصال الإلكتروني؛ راجع [حدود مصر](EGYPT_LIMITATIONS.md).
