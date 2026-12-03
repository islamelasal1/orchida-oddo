"""Validation engine — the reliability layer before anything leaves Odoo.

Spec: government portals reject any document that does not match the standard
schema; the smart engine validates every field *before* submission to prevent
repeated rejections. Combines:
  1. JSON-Schema structural validation of the canonical invoice.
  2. Business rules (tax IDs, mapped codes, totals consistency, dates...).
  3. Per-company configurable overrides (thresholds, required fields).
"""
from __future__ import annotations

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
    "MA": r"^\d{7,8}$",
    "OM": r"^OM\d{8,12}$",
}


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
]


def _defaults(company, doc_type: str = "invoice") -> dict:
    base = {
        "require_buyer_tax_for_business": True,
        "buyer_tax_threshold": 500.0,  # B2C transactions above this need a buyer ID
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
        issues.append(
            Issue("buyer_tax_id_missing", "partner.vat",
                  "الرقم الضريبي للمشتري مطلوب لهذا المستند ولم يتم تسجيله في ملف العميل",
                  "Buyer tax ID is required for this document but missing on the partner profile")
        )
    elif vat and buyer_type != "foreign":
        pattern = TAX_ID_PATTERNS.get(partner.get("country", company.country_code), r"^.{5,20}$")
        if not re.match(pattern, vat):
            issues.append(
                Issue("buyer_tax_id_format", "partner.vat",
                      "الرقم الضريبي للمشتري غير مطابق للصيغة المعتمدة",
                      "Buyer tax ID does not match the expected format")
            )

    # 4) Code mappings ------------------------------------------------------
    if mapping.resolve(session, company.id, "payment", canonical["payment_method"]) is None:
        issues.append(
            Issue("payment_unmapped", "payment_method",
                  f"طريقة الدفع «{canonical['payment_method']}» غير معيّنة إلى كود معتمد",
                  f"Payment method '{canonical['payment_method']}' is not mapped to an approved code")
        )
    for i, line in enumerate(canonical["lines"]):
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
            * mapping.tax_rate(company.country_code, l["tax"]) / 100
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
    # Flexible rules: company-disabled rules are skipped (schema/bad_date are structural)
    return [i for i in issues if i.code not in disabled]
