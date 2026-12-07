"""Validation engine — the reliability layer before anything leaves Odoo.

Spec: government portals reject any document that does not match the standard
schema; the smart engine validates every field *before* submission to prevent
repeated rejections. Combines:
  1. JSON-Schema structural validation of the canonical invoice.
  2. Business rules (tax IDs, mapped codes, totals consistency, dates...).
  3. Per-company configurable overrides (thresholds, required fields).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from jsonschema import Draft202012Validator
from sqlalchemy.orm import Session

from . import mapping

CANONICAL_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["name", "doc_type", "issue_date", "currency", "partner", "lines", "payment_method"],
    "properties": {
        "name": {"type": "string", "minLength": 1, "maxLength": 80},
        "doc_type": {"enum": ["invoice", "credit_note", "supplier_invoice"]},
        "issue_date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
        "due_date": {"type": "string"},
        "currency": {"type": "string", "minLength": 3, "maxLength": 8},
        "payment_method": {"type": "string"},
        "partner": {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": {"type": "string", "minLength": 1},
                "vat": {"type": "string"},
                "type": {"enum": ["business", "person", "foreign"]},
                "country": {"type": "string"},
            },
        },
        "lines": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["name", "uom", "quantity", "unit_price", "tax"],
                "properties": {
                    "name": {"type": "string", "minLength": 1},
                    "uom": {"type": "string"},
                    "quantity": {"type": "number", "exclusiveMinimum": 0},
                    "unit_price": {"type": "number", "minimum": 0},
                    "discount_pct": {"type": "number", "minimum": 0, "maximum": 100},
                    "tax": {"type": "string"},
                },
            },
        },
        "amount_untaxed": {"type": "number"},
        "amount_tax": {"type": "number"},
        "amount_total": {"type": "number"},
    },
}

_validator = Draft202012Validator(CANONICAL_SCHEMA)

COUNTRY_CURRENCY = {"EG": "EGP", "AE": "AED", "SA": "SAR", "MA": "MAD", "OM": "OMR"}
TAX_ID_PATTERNS = {
    "EG": r"^\d{9,15}$",
    "SA": r"^3\d{13}3$",
    "AE": r"^1\d{14}$",
    # Morocco carries the IF (8 digits) and/or the ICE (15 digits). The ICE is
    # the identifier required on B2B e-invoices for both parties.
    "MA": r"^(\d{8}|\d{15})$",
    "OM": r"^OM\d{8,12}$",
}


def ice_checksum_valid(ice: str) -> bool:
    """Morocco ICE Mod-97 check key (informational, NOT a hard rejection).

    ICE = 9 enterprise digits + 4 branch digits + 2 check digits. The DGI
    formula: key = 97 - ((first13 * 100) mod 97), compared to the last 2 digits.
    ICEs issued before 2011 may not follow this and remain valid, so the
    connector treats a mismatch as a warning, never a blocking error.
    """
    if not (ice.isdigit() and len(ice) == 15):
        return False
    base13 = int(ice[:13])
    key = 97 - ((base13 * 100) % 97)
    return key == int(ice[13:])


@dataclass
class Issue:
    code: str
    field: str
    message: str  # Arabic (product language)
    message_en: str

    def as_dict(self) -> dict:
        return {"code": self.code, "field": self.field, "message": self.message, "message_en": self.message_en}


# Flexible validation rules (roadmap): every rule can be disabled per company,
# and overrides can be scoped per document type (invoice / credit_note).
RULE_CATALOG = [
    {"code": "schema", "ar": "مطابقة المخطط القياسي للبنية", "en": "Structural schema match", "disableable": False},
    {"code": "seller_tax_id", "ar": "صيغة الرقم الضريبي للمنشأة", "en": "Seller TIN format", "disableable": True},
    {"code": "buyer_tax_id_missing", "ar": "الرقم الضريبي للمشتري مطلوب", "en": "Buyer TIN required", "disableable": True},
    {"code": "buyer_tax_id_format", "ar": "صيغة الرقم الضريبي للمشتري", "en": "Buyer TIN format", "disableable": True},
    {"code": "payment_unmapped", "ar": "تعيين طريقة الدفع لكود معتمد", "en": "Payment method mapped", "disableable": True},
    {"code": "uom_unmapped", "ar": "ترجمة وحدة القياس إلى UnitCode", "en": "UoM mapped to UnitCode", "disableable": True},
    {"code": "tax_unmapped", "ar": "تعيين الفئة الضريبية لكود الهيئة", "en": "Tax category mapped", "disableable": True},
    {"code": "totals_mismatch", "ar": "اتساق الإجماليات مع البنود", "en": "Totals consistency", "disableable": True},
    {"code": "future_date", "ar": "تاريخ الإصدار ليس في المستقبل", "en": "Issue date not in future", "disableable": True},
    {"code": "bad_date", "ar": "صلاحية تاريخ الإصدار", "en": "Valid issue date", "disableable": False},
    {"code": "currency", "ar": "عملة المستند عملة الهيئة", "en": "Authority currency", "disableable": True},
    {"code": "sa_note_reference", "ar": "الإشعار يشير إلى الفاتورة الأصلية (BR-KSA-56)",
     "en": "Credit/debit note references the original invoice (BR-KSA-56)", "disableable": True},
    {"code": "sa_note_reason", "ar": "سبب إصدار الإشعار مطلوب (KSA-10)",
     "en": "Credit/debit note issuance reason required (KSA-10)", "disableable": True},
    {"code": "om_issue_window", "ar": "إصدار الفاتورة خلال 15 يوماً من التوريد",
     "en": "Invoice issued within 15 days of supply", "disableable": True},
    {"code": "eg_fx_rate", "ar": "سعر صرف الجنيه مطلوب للعملة الأجنبية",
     "en": "EGP exchange rate required for foreign currency", "disableable": True},
    {"code": "unsupported_tax_calculation", "ar": "حساب الضرائب المتعددة أو الثابتة أو الخصم غير مدعوم",
     "en": "Multiple, fixed or withholding tax calculation is not supported", "disableable": False},
    {"code": "invalid_tax_rate", "ar": "نسبة الضريبة غير صالحة", "en": "Invalid tax rate", "disableable": False},
    {"code": "tax_rate_required", "ar": "نسبة الضريبة أو الرسم مطلوبة للبند", "en": "Explicit line tax rate required", "disableable": False},
    {"code": "odoo_tax_category_missing", "ar": "حدد تصنيف الضريبة في Odoo", "en": "Odoo tax category required", "disableable": False},
    {"code": "eg_tax_category_rate", "ar": "النسبة لا تطابق تصنيف الضريبة المصرية", "en": "Rate does not match Egyptian tax category", "disableable": False},
]


def _defaults(company, doc_type: str = "invoice") -> dict:
    base = {
        "require_buyer_tax_for_business": True,
        # Current e-invoice threshold; e-receipts use a separate system.
        "buyer_tax_threshold": 25000.0 if company.country_code == "EG" else 500.0,
        "totals_tolerance": 0.05,
        "max_future_days": 1,
        "seller_tax_pattern": TAX_ID_PATTERNS.get(company.country_code, r"^.{5,20}$"),
        "disabled_rules": [],
        "per_type": {},
    }
    overrides = company.validation_overrides or {}
    base.update({k: v for k, v in overrides.items() if k != "per_type"})
    per_type = overrides.get("per_type") or {}
    if doc_type in per_type:
        base.update(per_type[doc_type])
    return base


def validate_invoice(session: Session, company, canonical: dict) -> list[Issue]:
    import re

    issues: list[Issue] = []
    cfg = _defaults(company, canonical.get("doc_type", "invoice"))
    disabled = set(cfg.get("disabled_rules") or [])

    # 1) Structural schema --------------------------------------------------
    for err in sorted(_validator.iter_errors(canonical), key=lambda e: str(e.path)):
        path = ".".join(str(p) for p in err.path) or "(root)"
        issues.append(Issue("schema", path, f"البنية غير مطابقة للمخطط: {err.message}", f"Schema violation: {err.message}"))
    if issues:
        return issues  # structural problems first; business rules need a valid shape

    # 2) Seller identity ----------------------------------------------------
    if not re.match(cfg["seller_tax_pattern"], company.tax_registration_number or ""):
        issues.append(
            Issue("seller_tax_id", "company.tax_registration_number",
                  "الرقم الضريبي للمنشأة غير مطابق لصيغة الهيئة",
                  "Seller tax registration number does not match the authority format")
        )

    # 3) Buyer profile ------------------------------------------------------
    partner = canonical["partner"]
    buyer_type = partner.get("type", "business")
    vat = (partner.get("vat") or "").strip()
    total = float(canonical.get("amount_total") or 0)
    needs_vat = (buyer_type == "business" and cfg["require_buyer_tax_for_business"]) or (
        buyer_type == "person" and total >= cfg["buyer_tax_threshold"]
    )
    if needs_vat and not vat:
        if company.country_code == "EG" and buyer_type == "person":
            message_ar = "الرقم القومي للمشتري مطلوب لهذا المستند ولم يتم تسجيله في ملف العميل"
            message_en = "Buyer national ID is required for this document but missing on the partner profile"
        else:
            message_ar = "الرقم الضريبي للمشتري مطلوب لهذا المستند ولم يتم تسجيله في ملف العميل"
            message_en = "Buyer tax ID is required for this document but missing on the partner profile"
        issues.append(Issue("buyer_tax_id_missing", "partner.vat", message_ar, message_en))
    elif vat and buyer_type != "foreign":
        if company.country_code == "EG" and buyer_type == "person":
            pattern = r"[0-9]{14}"
            message_ar = "الرقم القومي للمشتري المصري يجب أن يتكون من 14 رقماً"
            message_en = "Egyptian individual buyer national ID must contain 14 digits"
        else:
            pattern = TAX_ID_PATTERNS.get(partner.get("country", company.country_code), r"^.{5,20}$")
            message_ar = "الرقم الضريبي للمشتري غير مطابق للصيغة المعتمدة"
            message_en = "Buyer tax ID does not match the expected format"
        if not re.fullmatch(pattern, vat):
            issues.append(Issue("buyer_tax_id_format", "partner.vat", message_ar, message_en))

    # 4) Code mappings ------------------------------------------------------
    if mapping.resolve(session, company.id, "payment", canonical["payment_method"]) is None:
        issues.append(
            Issue("payment_unmapped", "payment_method",
                  f"طريقة الدفع «{canonical['payment_method']}» غير معيّنة إلى كود معتمد",
                  f"Payment method '{canonical['payment_method']}' is not mapped to an approved code")
        )
    for i, line in enumerate(canonical["lines"]):
        # The present canonical model has one percentage tax per line.  Fixed
        # amounts, withholding and multiple/grouped Odoo taxes cannot be
        # represented correctly, even when a mapping row exists.
        tax_target = mapping.resolve(session, company.id, "tax", line["tax"])
        if line.get("odoo_tax_category_missing"):
            issues.append(Issue("odoo_tax_category_missing", f"lines[{i}].tax",
                                "حدد تصنيف أوركيدا للضريبة في Odoo، حتى للضريبة الصفرية",
                                "Configure the Orchida tax category in Odoo, including for zero-rate taxes"))
        rate = line.get("tax_rate")
        if rate is not None:
            try:
                rate_value = float(rate)
                valid_rate = not isinstance(rate, bool) and math.isfinite(rate_value) and 0 <= rate_value <= 999
            except (TypeError, ValueError):
                valid_rate = False
            if not valid_rate:
                issues.append(Issue("invalid_tax_rate", f"lines[{i}].tax_rate",
                                    "نسبة الضريبة يجب أن تكون رقماً بين 0 و999",
                                    "Tax rate must be a finite number between 0 and 999"))
        elif company.country_code == "EG" and tax_target in {"T2", "T7", "T8", "T9", "T10"}:
            issues.append(Issue("tax_rate_required", f"lines[{i}].tax_rate",
                                "حدد نسبة الضريبة أو الرسم لهذا البند صراحةً",
                                "An explicit tax rate is required for this line"))
        # Egyptian VAT semantic keys determine subtype as well as the rate.
        # A contradictory override could otherwise emit e.g. 5% as V009.
        fixed_vat_rates = {"standard_vat": 14.0, "reduced_5": 5.0, "zero": 0.0,
                           "free_zone": 0.0, "exempt": 0.0, "non_taxable": 0.0}
        if company.country_code == "EG" and line["tax"] in fixed_vat_rates:
            effective = mapping.line_rate("EG", line)
            if not math.isclose(effective, fixed_vat_rates[line["tax"]], abs_tol=1e-9):
                issues.append(Issue("eg_tax_category_rate", f"lines[{i}].tax_rate",
                                    "نسبة الضريبة لا تطابق التصنيف المصري المختار",
                                    "Tax rate does not match the selected Egyptian tax category"))
        if line.get("unsupported_odoo_tax") or (
            company.country_code == "EG" and tax_target in {"T3", "T4", "T6", "T14"}
        ):
            issues.append(Issue(
                "unsupported_tax_calculation", f"lines[{i}].tax",
                "لا يدعم الموصل حالياً حساب الضرائب المتعددة أو الثابتة أو الخصم لهذا البند؛ لم يُرسل المستند",
                "Multiple, fixed or withholding taxes on this line are not yet supported; document not submitted",
            ))
        if mapping.resolve(session, company.id, "uom", line["uom"]) is None:
            issues.append(
                Issue("uom_unmapped", f"lines[{i}].uom",
                      f"وحدة القياس «{line['uom']}» غير مترجمة إلى UnitCode قياسي",
                      f"UoM '{line['uom']}' has no standard UnitCode mapping")
            )
        if mapping.resolve(session, company.id, "tax", line["tax"]) is None:
            issues.append(
                Issue("tax_unmapped", f"lines[{i}].tax",
                      f"الفئة الضريبية «{line['tax']}» غير معيّنة إلى كود الهيئة",
                      f"Tax category '{line['tax']}' has no authority code mapping")
            )

    # 5) Totals consistency ---------------------------------------------------
    net = round(sum(l["quantity"] * l["unit_price"] * (1 - l.get("discount_pct", 0) / 100) for l in canonical["lines"]), 2)
    tax = round(
        sum(
            l["quantity"] * l["unit_price"] * (1 - l.get("discount_pct", 0) / 100)
            * mapping.line_rate(company.country_code, l) / 100
            for l in canonical["lines"]
        ),
        2,
    )
    tol = cfg["totals_tolerance"]
    for field, expected in (("amount_untaxed", net), ("amount_tax", tax), ("amount_total", round(net + tax, 2))):
        if field in canonical and abs(float(canonical[field]) - expected) > tol:
            issues.append(
                Issue("totals_mismatch", field,
                      f"الإجمالي «{field}» غير متسق مع تفاصيل البنود (المتوقع {expected})",
                      f"Total '{field}' inconsistent with line details (expected {expected})")
            )

    # 6) Dates / currency -----------------------------------------------------
    try:
        issued = date.fromisoformat(canonical["issue_date"])
        if issued > date.today() + timedelta(days=cfg["max_future_days"]):
            issues.append(Issue("future_date", "issue_date", "تاريخ الإصدار في المستقبل", "Issue date is in the future"))
    except ValueError:
        issues.append(Issue("bad_date", "issue_date", "تاريخ الإصدار غير صالح", "Invalid issue date"))
    expected_ccy = COUNTRY_CURRENCY.get(company.country_code)
    if expected_ccy and canonical["currency"] != expected_ccy:
        issues.append(
            Issue("currency", "currency",
                  f"عملة المستند يجب أن تكون {expected_ccy} لهذه الهيئة",
                  f"Document currency must be {expected_ccy} for this authority")
        )
    # 7) Authority-specific document rules ------------------------------------
    country = company.country_code
    if country == "SA" and canonical.get("doc_type") == "credit_note":
        # BR-KSA-56: the note must reference the exact original invoice number.
        if not (canonical.get("original_invoice") or "").strip():
            issues.append(
                Issue("sa_note_reference", "original_invoice",
                      "إشعار الدائن/المدين يجب أن يشير إلى رقم الفاتورة الأصلية",
                      "Credit/debit note must reference the original invoice number (BR-KSA-56)")
            )
        # KSA-10 / BR-KSA-17: a substantive issuance reason is mandatory.
        if not (canonical.get("reason") or "").strip():
            issues.append(
                Issue("sa_note_reason", "reason",
                      "سبب إصدار الإشعار مطلوب (إلغاء/تعديل التوريد، تغيير القيمة، أو رد السلع)",
                      "Issuance reason is required on credit/debit notes (KSA-10)")
            )
    if country == "OM" and canonical.get("delivery_date"):
        # OTA: the tax invoice must be issued within 15 days of the supply date.
        try:
            supply = date.fromisoformat(canonical["delivery_date"])
            if date.fromisoformat(canonical["issue_date"]) > supply + timedelta(days=15):
                issues.append(
                    Issue("om_issue_window", "issue_date",
                          "يجب إصدار الفاتورة خلال 15 يوماً من تاريخ التوريد",
                          "Invoice must be issued within 15 days of the supply date")
                )
        except ValueError:
            pass
    if country == "EG" and canonical["currency"] != "EGP" and not float(canonical.get("currency_exchange_rate") or 0):
        # ETA: foreign-currency documents require currencyExchangeRate + amountEGP.
        issues.append(
            Issue("eg_fx_rate", "currency_exchange_rate",
                  "سعر صرف الجنيه المصري مطلوب للفاتورة بالعملة الأجنبية",
                  "EGP exchange rate is required for foreign-currency invoices")
        )
    # Only explicitly disableable catalog rules can be bypassed. Safety and
    # structural rules cannot be switched off through crafted API overrides.
    disableable = {rule["code"] for rule in RULE_CATALOG if rule["disableable"]}
    return [i for i in issues if i.code not in disabled or i.code not in disableable]
