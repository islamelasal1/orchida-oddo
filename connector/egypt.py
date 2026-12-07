"""Egypt business support — activity codes (ISIC4) + business profiles.

Egypt is the connector's default country. This module supplies a curated sample of ETA activity codes and business profiles.
Users must check the registered activity and tax treatment; profiles suggest
tax categories but do not configure taxes. See docs/EGYPT_LIMITATIONS.md.

Tax mapping examples (not all supported by the calculator; see limitations),
based on ETA SDK + VAT Law 67/2016 as amended by
Law 157/2025 and Law 149/2026):
  * standard_vat   T1/V009  14%   general goods & services
  * reduced_5      T1/V010   5%   machinery/equipment/medical devices for production
  * zero           T1/V001   0%   exports
  * free_zone      T1/V002   0%   free-zone supplies
  * exempt         T1/V003   0%   exempt (health, education, finance, ...)
  * non_taxable    T1/V004   0%   out of scope
  * table_percentage T2      %    schedule tax (non-creditable, rate per product)
  * table_fixed    T3        amt  schedule tax (fixed amount per unit)
  * withholding    T4        %    WHT (contracting W001 / professional W010 ...)
  * stamp_percentage T5 / stamp_fixed T6   stamp duty
  * entertainment  T7, service_charge T9, municipality_fee T10, resource_fee T8
    (rate supplied per line via `tax_rate`, since it varies by venue/product)

Schedule tax (T2/T3) is charged once on listed goods/services IN ADDITION to VAT
and is not creditable. Contracting moved from 5% schedule to 14% standard VAT
from 18 July 2025 (Law 157/2025). The 5% rate applies to production machinery,
equipment and (from 29 July 2026) medical devices, excluding buses/passenger cars.
"""
from __future__ import annotations

# --- ISIC Rev.4 activity codes used by ETA (taxpayerActivityCode) ------------
# Each: code, Arabic label, English label, sector key.
EG_ACTIVITIES: list[dict] = [
    # Agriculture & food production
    {"code": "0111", "ar": "زراعة الحبوب والبقوليات", "en": "Growing of cereals and legumes", "sector": "agriculture"},
    {"code": "0113", "ar": "زراعة الخضر والفاكهة", "en": "Growing of vegetables and fruits", "sector": "agriculture"},
    {"code": "0141", "ar": "تربية الماشية", "en": "Raising of cattle and buffaloes", "sector": "agriculture"},
    {"code": "0150", "ar": "الزراعة المختلطة", "en": "Mixed farming", "sector": "agriculture"},
    {"code": "0311", "ar": "الصيد البحري", "en": "Marine fishing", "sector": "agriculture"},
    {"code": "1010", "ar": "تجهيز وتعليب اللحوم", "en": "Processing and preserving of meat", "sector": "manufacturing"},
    {"code": "1030", "ar": "تجهيز الخضر والفاكهة", "en": "Processing of fruit and vegetables", "sector": "manufacturing"},
    {"code": "1040", "ar": "صناعة الزيوت والدهون", "en": "Manufacture of vegetable and animal oils", "sector": "manufacturing"},
    {"code": "1050", "ar": "صناعة منتجات الألبان", "en": "Manufacture of dairy products", "sector": "manufacturing"},
    {"code": "1061", "ar": "طحن الحبوب", "en": "Manufacture of grain mill products", "sector": "manufacturing"},
    {"code": "1071", "ar": "صناعة المخبوزات", "en": "Manufacture of bakery products", "sector": "manufacturing"},
    {"code": "1079", "ar": "صناعة منتجات غذائية أخرى", "en": "Manufacture of other food products", "sector": "manufacturing"},
    {"code": "1104", "ar": "صناعة المشروبات المرطبة", "en": "Manufacture of soft drinks", "sector": "manufacturing"},
    # Manufacturing & industry
    {"code": "1311", "ar": "تجهيز ألياف نسجية", "en": "Preparation of textile fibres", "sector": "manufacturing"},
    {"code": "1410", "ar": "صناعة الملابس", "en": "Manufacture of wearing apparel", "sector": "manufacturing"},
    {"code": "1511", "ar": "دباغة الجلود", "en": "Tanning and dressing of leather", "sector": "manufacturing"},
    {"code": "1701", "ar": "صناعة الورق", "en": "Manufacture of pulp, paper and paperboard", "sector": "manufacturing"},
    {"code": "1811", "ar": "الطباعة", "en": "Printing", "sector": "manufacturing"},
    {"code": "2011", "ar": "صناعة الكيماويات الأساسية", "en": "Manufacture of basic chemicals", "sector": "manufacturing"},
    {"code": "2023", "ar": "صناعة الصابون والمنظفات", "en": "Manufacture of soap and detergents", "sector": "manufacturing"},
    {"code": "2100", "ar": "صناعة المستحضرات الصيدلية", "en": "Manufacture of pharmaceuticals", "sector": "manufacturing"},
    {"code": "2220", "ar": "صناعة المنتجات البلاستيكية", "en": "Manufacture of plastics products", "sector": "manufacturing"},
    {"code": "2394", "ar": "صناعة الأسمنت", "en": "Manufacture of cement", "sector": "manufacturing"},
    {"code": "2410", "ar": "صناعة الحديد والصلب", "en": "Manufacture of basic iron and steel", "sector": "manufacturing"},
    {"code": "2511", "ar": "صناعة المنتجات المعدنية الإنشائية", "en": "Manufacture of structural metal products", "sector": "manufacturing"},
    {"code": "2599", "ar": "صناعة منتجات معدنية أخرى", "en": "Manufacture of other fabricated metal products", "sector": "manufacturing"},
    {"code": "2750", "ar": "صناعة الأجهزة المنزلية", "en": "Manufacture of domestic appliances", "sector": "manufacturing"},
    {"code": "2811", "ar": "صناعة المحركات والتوربينات", "en": "Manufacture of engines and turbines", "sector": "manufacturing"},
    {"code": "3100", "ar": "صناعة الأثاث", "en": "Manufacture of furniture", "sector": "manufacturing"},
    {"code": "3250", "ar": "صناعة الأجهزة الطبية", "en": "Manufacture of medical and dental instruments", "sector": "manufacturing"},
    {"code": "3510", "ar": "توليد ونقل الكهرباء", "en": "Electric power generation and transmission", "sector": "utilities"},
    {"code": "3600", "ar": "تجميع ومعالجة المياه", "en": "Water collection, treatment and supply", "sector": "utilities"},
    # Construction & contracting
    {"code": "4100", "ar": "تشييد المباني", "en": "Construction of buildings", "sector": "construction"},
    {"code": "4210", "ar": "تشييد الطرق والسكك الحديدية", "en": "Construction of roads and railways", "sector": "construction"},
    {"code": "4220", "ar": "تشييد مشاريع المرافق", "en": "Construction of utility projects", "sector": "construction"},
    {"code": "4321", "ar": "التركيبات الكهربائية", "en": "Electrical installation", "sector": "construction"},
    {"code": "4322", "ar": "السباكة والتكييف", "en": "Plumbing, heat and air-conditioning installation", "sector": "construction"},
    {"code": "4330", "ar": "استكمال وتشطيب المباني", "en": "Building completion and finishing", "sector": "construction"},
    # Trade (wholesale & retail)
    {"code": "4510", "ar": "بيع السيارات", "en": "Sale of motor vehicles", "sector": "trade"},
    {"code": "4530", "ar": "بيع قطع غيار السيارات", "en": "Sale of motor vehicle parts", "sector": "trade"},
    {"code": "4620", "ar": "تجارة جملة — مواد زراعية", "en": "Wholesale of agricultural raw materials", "sector": "trade"},
    {"code": "4630", "ar": "تجارة جملة — أغذية ومشروبات", "en": "Wholesale of food, beverages and tobacco", "sector": "trade"},
    {"code": "4649", "ar": "تجارة جملة — سلع منزلية أخرى", "en": "Wholesale of other household goods", "sector": "trade"},
    {"code": "4651", "ar": "تجارة جملة — حاسبات وبرمجيات", "en": "Wholesale of computers and software", "sector": "trade"},
    {"code": "4659", "ar": "تجارة جملة — آلات ومعدات أخرى", "en": "Wholesale of other machinery and equipment", "sector": "trade"},
    {"code": "4690", "ar": "تجارة جملة غير متخصصة", "en": "Non-specialized wholesale trade", "sector": "trade"},
    {"code": "4711", "ar": "تجزئة — متاجر غير متخصصة (أغذية)", "en": "Retail in non-specialized stores (food)", "sector": "trade"},
    {"code": "4719", "ar": "تجزئة — متاجر غير متخصصة أخرى", "en": "Other retail in non-specialized stores", "sector": "trade"},
    {"code": "4721", "ar": "تجزئة أغذية في متاجر متخصصة", "en": "Retail of food in specialized stores", "sector": "trade"},
    {"code": "4741", "ar": "تجزئة حاسبات واتصالات", "en": "Retail of computers and telecom equipment", "sector": "trade"},
    {"code": "4752", "ar": "تجزئة أدوات ومواد بناء", "en": "Retail of hardware, paints and glass", "sector": "trade"},
    {"code": "4771", "ar": "تجزئة ملابس وأحذية", "en": "Retail of clothing and footwear", "sector": "trade"},
    {"code": "4772", "ar": "تجزئة أدوية ومستلزمات طبية", "en": "Retail of pharmaceuticals and medical goods", "sector": "trade"},
    {"code": "4791", "ar": "تجزئة عبر الإنترنت", "en": "Retail via mail order or internet", "sector": "trade"},
    # Transport & logistics
    {"code": "4921", "ar": "نقل ركاب بري حضري", "en": "Urban and suburban passenger land transport", "sector": "transport"},
    {"code": "4923", "ar": "نقل البضائع بريًا", "en": "Freight transport by road", "sector": "transport"},
    {"code": "5110", "ar": "نقل ركاب جوي", "en": "Passenger air transport", "sector": "transport"},
    {"code": "5210", "ar": "التخزين والمستودعات", "en": "Warehousing and storage", "sector": "transport"},
    {"code": "5224", "ar": "مناولة البضائع", "en": "Cargo handling", "sector": "transport"},
    {"code": "5320", "ar": "خدمات البريد السريع", "en": "Courier activities", "sector": "transport"},
    # Hospitality & food service
    {"code": "5510", "ar": "الفنادق والمنتجعات", "en": "Hotels and resorts", "sector": "hospitality"},
    {"code": "5590", "ar": "إقامة أخرى", "en": "Other accommodation", "sector": "hospitality"},
    {"code": "5610", "ar": "المطاعم وخدمات الطعام", "en": "Restaurants and mobile food service", "sector": "hospitality"},
    {"code": "5621", "ar": "تقديم الطعام للمناسبات", "en": "Event catering", "sector": "hospitality"},
    {"code": "5630", "ar": "تقديم المشروبات", "en": "Beverage serving activities", "sector": "hospitality"},
    # IT, telecom & media
    {"code": "5820", "ar": "نشر البرمجيات", "en": "Software publishing", "sector": "technology"},
    {"code": "6110", "ar": "الاتصالات السلكية", "en": "Wired telecommunications", "sector": "technology"},
    {"code": "6120", "ar": "الاتصالات اللاسلكية", "en": "Wireless telecommunications", "sector": "technology"},
    {"code": "6201", "ar": "برمجة الحاسبات", "en": "Computer programming activities", "sector": "technology"},
    {"code": "6202", "ar": "استشارات الحاسبات", "en": "Computer consultancy activities", "sector": "technology"},
    {"code": "6311", "ar": "معالجة البيانات والاستضافة", "en": "Data processing and hosting", "sector": "technology"},
    # Financial & insurance
    {"code": "6419", "ar": "وساطة نقدية أخرى", "en": "Other monetary intermediation", "sector": "finance"},
    {"code": "6492", "ar": "منح ائتمان آخر", "en": "Other credit granting", "sector": "finance"},
    {"code": "6511", "ar": "تأمين الحياة", "en": "Life insurance", "sector": "finance"},
    {"code": "6512", "ar": "تأمين غير الحياة", "en": "Non-life insurance", "sector": "finance"},
    # Real estate & professional
    {"code": "6810", "ar": "عقارات مملوكة", "en": "Real estate activities with own property", "sector": "real_estate"},
    {"code": "6820", "ar": "عقارات بالعمولة", "en": "Real estate activities on a fee basis", "sector": "real_estate"},
    {"code": "6910", "ar": "الأنشطة القانونية", "en": "Legal activities", "sector": "professional"},
    {"code": "6920", "ar": "المحاسبة والمراجعة", "en": "Accounting, bookkeeping and auditing", "sector": "professional"},
    {"code": "7020", "ar": "استشارات إدارية", "en": "Management consultancy activities", "sector": "professional"},
    {"code": "7110", "ar": "الهندسة والاستشارات الهندسية", "en": "Architectural and engineering activities", "sector": "professional"},
    {"code": "7310", "ar": "الإعلان", "en": "Advertising", "sector": "professional"},
    {"code": "7490", "ar": "أنشطة مهنية وعلمية أخرى", "en": "Other professional, scientific and technical activities", "sector": "professional"},
    {"code": "7500", "ar": "الأنشطة البيطرية", "en": "Veterinary activities", "sector": "professional"},
    # Education
    {"code": "8510", "ar": "التعليم الابتدائي", "en": "Pre-primary and primary education", "sector": "education"},
    {"code": "8521", "ar": "التعليم الثانوي العام", "en": "General secondary education", "sector": "education"},
    {"code": "8530", "ar": "التعليم العالي", "en": "Higher education", "sector": "education"},
    {"code": "8549", "ar": "تعليم آخر", "en": "Other education", "sector": "education"},
    # Health & social
    {"code": "8610", "ar": "أنشطة المستشفيات", "en": "Hospital activities", "sector": "health"},
    {"code": "8620", "ar": "الممارسة الطبية وطب الأسنان", "en": "Medical and dental practice activities", "sector": "health"},
    {"code": "8690", "ar": "أنشطة صحة بشرية أخرى", "en": "Other human health activities", "sector": "health"},
    # Arts, entertainment & recreation
    {"code": "9000", "ar": "الأنشطة الإبداعية والفنية", "en": "Creative, arts and entertainment activities", "sector": "entertainment"},
    {"code": "9311", "ar": "تشغيل المرافق الرياضية", "en": "Operation of sports facilities", "sector": "entertainment"},
    {"code": "9321", "ar": "مدن الملاهي", "en": "Activities of amusement parks", "sector": "entertainment"},
    {"code": "9329", "ar": "أنشطة ترفيهية أخرى", "en": "Other amusement and recreation activities", "sector": "entertainment"},
    # Other services
    {"code": "7911", "ar": "وكالات السفر", "en": "Travel agency activities", "sector": "services"},
    {"code": "8010", "ar": "خدمات الأمن الخاص", "en": "Private security activities", "sector": "services"},
    {"code": "8121", "ar": "تنظيف المباني", "en": "General cleaning of buildings", "sector": "services"},
    {"code": "9511", "ar": "إصلاح الحاسبات", "en": "Repair of computers", "sector": "services"},
    {"code": "9602", "ar": "الحلاقة والتجميل", "en": "Hairdressing and beauty treatment", "sector": "services"},
]

EG_SECTORS: dict[str, dict] = {
    "agriculture": {"ar": "الزراعة والصيد", "en": "Agriculture & fishing"},
    "manufacturing": {"ar": "التصنيع والصناعة", "en": "Manufacturing & industry"},
    "utilities": {"ar": "المرافق (كهرباء/مياه)", "en": "Utilities"},
    "construction": {"ar": "التشييد والمقاولات", "en": "Construction & contracting"},
    "trade": {"ar": "التجارة (جملة وتجزئة)", "en": "Trade (wholesale & retail)"},
    "transport": {"ar": "النقل واللوجستيات", "en": "Transport & logistics"},
    "hospitality": {"ar": "الضيافة والمطاعم", "en": "Hospitality & food service"},
    "technology": {"ar": "تكنولوجيا المعلومات والاتصالات", "en": "IT & telecom"},
    "finance": {"ar": "الخدمات المالية والتأمين", "en": "Finance & insurance"},
    "real_estate": {"ar": "العقارات", "en": "Real estate"},
    "professional": {"ar": "الخدمات المهنية", "en": "Professional services"},
    "education": {"ar": "التعليم", "en": "Education"},
    "health": {"ar": "الرعاية الصحية", "en": "Healthcare"},
    "entertainment": {"ar": "الترفيه والملاهي", "en": "Entertainment & recreation"},
    "services": {"ar": "خدمات أخرى", "en": "Other services"},
}

# --- Business profiles: pre-select activity + tax regime + validation --------
# taxes lists the semantic tax keys relevant to the business (the wizard shows
# them; the company can map/use any). buyer_tax_threshold is the B2C buyer-ID
# threshold (EGP) — configurable per company.
EG_BUSINESS_PROFILES: list[dict] = [
    {"key": "wholesale", "ar": "تجارة الجملة", "en": "Wholesale trade", "activity_code": "4690",
     "taxes": ["standard_vat", "zero", "exempt", "table_percentage"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "ضريبة قيمة مضافة 14%، والتصدير بنسبة صفرية (V001).", "notes_en": "14% VAT; exports zero-rated (V001)."},
    {"key": "retail", "ar": "تجارة التجزئة", "en": "Retail trade", "activity_code": "4711",
     "taxes": ["standard_vat", "exempt", "table_percentage"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "بيع للأفراد؛ هوية المشتري مطلوبة فوق الحد المحدد.", "notes_en": "B2C sales; buyer ID required above the threshold."},
    {"key": "manufacturing", "ar": "التصنيع والصناعة", "en": "Manufacturing", "activity_code": "1079",
     "taxes": ["standard_vat", "reduced_5", "table_percentage", "zero"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% عام؛ 5% للآلات والمعدات المستخدمة في الإنتاج (V010).", "notes_en": "14% general; 5% on production machinery/equipment (V010)."},
    {"key": "food_beverage", "ar": "أغذية ومشروبات", "en": "Food & beverages", "activity_code": "1071",
     "taxes": ["standard_vat", "exempt", "table_percentage"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "بعض السلع معفاة؛ سلع الجدول تحمل ضريبة جدول إضافية.", "notes_en": "Some items exempt; schedule goods carry additional schedule tax."},
    {"key": "restaurant", "ar": "مطاعم وكافيهات", "en": "Restaurants & cafés", "activity_code": "5610",
     "taxes": ["standard_vat", "service_charge"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة؛ رسم خدمة يُحدد نسبته لكل بند.", "notes_en": "14% VAT; service charge rate set per line."},
    {"key": "hotel_tourism", "ar": "فنادق وسياحة", "en": "Hotels & tourism", "activity_code": "5510",
     "taxes": ["standard_vat", "service_charge", "municipality_fee"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة؛ رسوم خدمة ومحليات تُحدد لكل بند.", "notes_en": "14% VAT; service & municipality fees set per line."},
    {"key": "contracting", "ar": "مقاولات وتشييد", "en": "Contracting & construction", "activity_code": "4100",
     "taxes": ["standard_vat", "withholding"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة منذ 18 يوليو 2025 (قانون 157/2025)؛ خصم تحت حساب الضريبة.", "notes_en": "14% VAT since 18 Jul 2025 (Law 157/2025); WHT applies."},
    {"key": "transport", "ar": "نقل ولوجستيات", "en": "Transport & logistics", "activity_code": "4923",
     "taxes": ["standard_vat", "zero"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% للنقل المحلي؛ النقل الدولي بنسبة صفرية.", "notes_en": "14% domestic; international transport zero-rated."},
    {"key": "healthcare", "ar": "رعاية صحية", "en": "Healthcare", "activity_code": "8610",
     "taxes": ["exempt", "reduced_5", "standard_vat"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "الخدمات الطبية معفاة (V003)؛ الأجهزة الطبية للإنتاج 5% (V010).", "notes_en": "Medical services exempt (V003); production medical devices 5% (V010)."},
    {"key": "education", "ar": "تعليم وتدريب", "en": "Education & training", "activity_code": "8530",
     "taxes": ["exempt", "standard_vat"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "الخدمات التعليمية معفاة (V003).", "notes_en": "Educational services exempt (V003)."},
    {"key": "it_software", "ar": "برمجيات وتقنية معلومات", "en": "IT & software", "activity_code": "6201",
     "taxes": ["standard_vat", "zero"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% محليًا؛ تصدير الخدمات بنسبة صفرية (V001).", "notes_en": "14% local; exported services zero-rated (V001)."},
    {"key": "professional", "ar": "خدمات مهنية واستشارية", "en": "Professional & consulting", "activity_code": "6920",
     "taxes": ["standard_vat", "withholding"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة؛ أتعاب مهنية تخضع للخصم (W010).", "notes_en": "14% VAT; professional fees subject to WHT (W010)."},
    {"key": "export", "ar": "تصدير", "en": "Export", "activity_code": "4690",
     "taxes": ["zero"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "الصادرات بنسبة صفرية (T1/V001).", "notes_en": "Exports zero-rated (T1/V001)."},
    {"key": "free_zone", "ar": "مناطق حرة", "en": "Free zone", "activity_code": "4690",
     "taxes": ["free_zone", "zero"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "توريدات المناطق الحرة (T1/V002).", "notes_en": "Free-zone supplies (T1/V002)."},
    {"key": "agriculture", "ar": "زراعة واستزراع", "en": "Agriculture & farming", "activity_code": "0111",
     "taxes": ["exempt", "non_taxable", "standard_vat"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "بعض المنتجات الزراعية معفاة أو غير خاضعة.", "notes_en": "Some agricultural products exempt or out of scope."},
    {"key": "real_estate", "ar": "عقارات", "en": "Real estate", "activity_code": "6810",
     "taxes": ["standard_vat", "exempt"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% على التأجير التجاري؛ بعض المعاملات معفاة.", "notes_en": "14% on commercial leasing; some transactions exempt."},
    {"key": "finance", "ar": "خدمات مالية وتأمين", "en": "Finance & insurance", "activity_code": "6419",
     "taxes": ["exempt", "standard_vat"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "معظم الخدمات المالية والتأمين معفاة (V003).", "notes_en": "Most financial & insurance services exempt (V003)."},
    {"key": "entertainment", "ar": "ترفيه وملاهي", "en": "Entertainment & recreation", "activity_code": "9329",
     "taxes": ["entertainment", "standard_vat"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "ضريبة ملاهي (T7) تُحدد نسبتها لكل بند.", "notes_en": "Entertainment tax (T7) rate set per line."},
    {"key": "telecom", "ar": "اتصالات", "en": "Telecommunications", "activity_code": "6110",
     "taxes": ["standard_vat", "table_percentage"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة؛ بعض الخدمات تحمل ضريبة جدول.", "notes_en": "14% VAT; some services carry schedule tax."},
    {"key": "import", "ar": "استيراد", "en": "Import", "activity_code": "4690",
     "taxes": ["standard_vat", "table_percentage", "withholding"], "buyer_tax_threshold": 25000.0,
     "notes_ar": "14% قيمة مضافة؛ سلع الجدول تحمل ضريبة إضافية عند الاستيراد.", "notes_en": "14% VAT; schedule goods carry additional tax on import."},
]


def activities(sector: str | None = None) -> list[dict]:
    return [a for a in EG_ACTIVITIES if sector is None or a["sector"] == sector]


def activity(code: str) -> dict | None:
    return next((a for a in EG_ACTIVITIES if a["code"] == code), None)


def profile(key: str) -> dict | None:
    return next((p for p in EG_BUSINESS_PROFILES if p["key"] == key), None)


def catalog() -> dict:
    """Full Egypt business catalog for the setup wizard / settings screen."""
    return {
        "country": "EG",
        "sectors": [{"key": k, **v} for k, v in EG_SECTORS.items()],
        "activities": EG_ACTIVITIES,
        "profiles": EG_BUSINESS_PROFILES,
    }
