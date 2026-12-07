"""Per-country setup templates (roadmap item — now implemented).

Prebuilt configuration models per country so a company operating in a new
geography can be onboarded in minutes: adapter, currency, TIN format, activity
code, validation defaults and notification defaults — all applied by the
setup wizard (dashboard) or POST /api/v1/setup/company.
"""
from __future__ import annotations

from . import adapters, egypt
from .validation import TAX_ID_PATTERNS

TEMPLATES: dict[str, dict] = {
    "EG": {
        "country": "EG", "country_ar": "مصر", "country_en": "Egypt", "flag": "🇪🇬",
        "authority": "ETA", "currency": "EGP", "activity_code": "4620",
        "tin_pattern": TAX_ID_PATTERNS["EG"], "tin_example": "300125478912",
        "tin_help_ar": "الرقم الضريبي المصري: 9 إلى 15 رقماً",
        "tin_help_en": "Egyptian TIN: 9–15 digits",
        "validation_overrides": {"buyer_tax_threshold": 25000.0, "require_buyer_tax_for_business": True},
        "notes_ar": "فاتورة إلكترونية JSON بمخطط ETA، أكواد أصناف EGS/GS1، حد 25,000 جنيه لهوية المشتري للأفراد.",
        "notes_en": "ETA JSON e-invoice, EGS/GS1 item codes, EGP 25,000 buyer-ID threshold for individuals.",
    },
    "AE": {
        "country": "AE", "country_ar": "الإمارات", "country_en": "United Arab Emirates", "flag": "🇦🇪",
        "authority": "FTA", "currency": "AED", "activity_code": "5190",
        "tin_pattern": TAX_ID_PATTERNS["AE"], "tin_example": "100234567800003",
        "tin_help_ar": "TRN الإماراتي: 15 رقماً يبدأ بـ 1",
        "tin_help_en": "UAE TRN: 15 digits starting with 1",
        "validation_overrides": {"buyer_tax_threshold": 1000000.0, "require_buyer_tax_for_business": True},
        "notes_ar": "UBL 2.1 وفق Peppol PINT AE، ضريبة قياسية 5%.",
        "notes_en": "UBL 2.1 per Peppol PINT AE, standard VAT 5%.",
    },
    "SA": {
        "country": "SA", "country_ar": "السعودية", "country_en": "Saudi Arabia", "flag": "🇸🇦",
        "authority": "ZATCA", "currency": "SAR", "activity_code": "4711",
        "tin_pattern": TAX_ID_PATTERNS["SA"], "tin_example": "310123456700003",
        "tin_help_ar": "الرقم الضريبي السعودي: 15 رقماً يبدأ وينتهي بـ 3",
        "tin_help_en": "KSA VAT number: 15 digits, starts and ends with 3",
        "validation_overrides": {"buyer_tax_threshold": 1000000.0, "require_buyer_tax_for_business": True},
        "notes_ar": "فاتورة UBL 2.1 (المرحلة الثانية)، ضريبة 15%، عنوان وطني إلزامي (مبنى 4 أرقام، رمز بريدي 5).",
        "notes_en": "UBL 2.1 Fatoora (phase 2), 15% VAT, national address required (4-digit building, 5-digit postal).",
    },
    "MA": {
        "country": "MA", "country_ar": "المغرب", "country_en": "Morocco", "flag": "🇲🇦",
        "authority": "DGI", "currency": "MAD", "activity_code": "4620",
        "tin_pattern": TAX_ID_PATTERNS["MA"], "tin_example": "12345678",
        "tin_help_ar": "المعرّف المغربي: IF (8 أرقام) أو ICE (15 رقماً) — الأخير إلزامي للفواتير B2B",
        "tin_help_en": "Moroccan ID: IF (8 digits) or ICE (15 digits) — ICE required on B2B invoices",
        "validation_overrides": {"buyer_tax_threshold": 1000000.0, "require_buyer_tax_for_business": True},
        "notes_ar": "UBL 2.1 للمديرية العامة للضرائب، TVA قياسية 20%.",
        "notes_en": "DGI UBL 2.1, standard TVA 20%.",
    },
    "OM": {
        "country": "OM", "country_ar": "عُمان", "country_en": "Oman", "flag": "🇴🇲",
        "authority": "OTA", "currency": "OMR", "activity_code": "4620",
        "tin_pattern": TAX_ID_PATTERNS["OM"], "tin_example": "OM12345678",
        "tin_help_ar": "الرقم الضريبي العُماني: OM متبوعة بـ 8–12 رقماً",
        "tin_help_en": "Oman VATIN: OM followed by 8–12 digits",
        "validation_overrides": {"buyer_tax_threshold": 1000000.0, "require_buyer_tax_for_business": True},
        "notes_ar": "UBL 2.1 لجهاز الضرائب، ضريبة قياسية 5%.",
        "notes_en": "OTA UBL 2.1, standard VAT 5%.",
    },
}


def template_list() -> list[dict]:
    out = []
    for key, tpl in TEMPLATES.items():
        ad = adapters.get_for_country(key)
        out.append({**tpl, "adapter_key": ad.key, "format": ad.format,
                    "name_ar": ad.name_ar, "name_en": ad.name_en})
    return out


def company_spec_from_template(country: str, body: dict) -> dict:
    tpl = TEMPLATES.get(country)
    if tpl is None:
        raise KeyError(f"No setup template for country '{country}'")
    ad = adapters.get_for_country(country)
    # Egypt: a business profile pre-selects the ISIC activity code and the B2C
    # buyer-ID threshold; an explicit activity_code in the body still wins.
    activity_code = body.get("activity_code") or tpl["activity_code"]
    validation_overrides = dict(tpl["validation_overrides"])
    business_profile = None
    if country == "EG" and body.get("business_profile"):
        prof = egypt.profile(body["business_profile"])
        if prof is None:
            raise KeyError(f"Unknown Egypt business profile '{body['business_profile']}'")
        business_profile = prof["key"]
        activity_code = body.get("activity_code") or prof["activity_code"]
        validation_overrides["buyer_tax_threshold"] = prof["buyer_tax_threshold"]
    return {
        "code": body["code"],
        "name": body["name"],
        "legal_name": body.get("legal_name") or body["name"],
        "country_code": country,
        "tax_registration_number": body["tax_registration_number"],
        "currency": tpl["currency"],
        "activity_code": activity_code,
        "business_profile": business_profile,
        "branch": body.get("branch", "0"),
        "cert_days": int(body.get("cert_days", 365)),
        # National address (ZATCA KSA-3 seller address / ETA issuer.address).
        "street": body.get("street", ""),
        "building_number": body.get("building_number", ""),
        "district": body.get("district", ""),
        "city": body.get("city", ""),
        "region": body.get("region", ""),
        "postal_code": body.get("postal_code", ""),
        "plot_identification": body.get("plot_identification", ""),
        "validation_overrides": validation_overrides,
        "alert_email": body.get("alert_email", ""),
        "alert_phone": body.get("alert_phone", ""),
        "adapter_key": ad.key,
    }
