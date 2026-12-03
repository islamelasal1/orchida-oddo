"""Data mapping engine — Odoo internals -> standard tax codes, per company.

Spec: "Data governance & mapping engine" — precise mapping of payment methods,
tax category codes, UoM -> UnitCodes (e.g. EA) without touching the inventory
structure. All tables are per-company and editable at runtime (dashboard/API).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import MappingRule

# Odoo UoM name -> UN/ECE Recommendation 20 unit code
DEFAULT_UOM: dict[str, tuple[str, str]] = {
    "Units": ("EA", "وحدة / Each"),
    "Dozen(s)": ("DZN", "دستة"),
    "kg": ("KGM", "كيلوجرام"),
    "g": ("GRM", "جرام"),
    "Ton(s)": ("TNE", "طن"),
    "L": ("LTR", "لتر"),
    "m": ("MTR", "متر"),
    "m²": ("MTK", "متر مربع"),
    "m³": ("MTQ", "متر مكعب"),
    "cm": ("CMT", "سنتيمتر"),
    "Hour(s)": ("HUR", "ساعة"),
    "Day(s)": ("DAY", "يوم"),
    "Box": ("BX", "صندوق"),
    "Pack": ("PK", "عبوة"),
    "Set": ("SET", "طقم"),
    "Pair": ("PR", "زوج"),
}

# Tax category keys (Odoo semantic tags) -> country code + rate
TAX_CODES: dict[str, dict[str, tuple[str, float, str]]] = {
    "EG": {
        "standard_vat": ("T1", 14.0, "ضريبة القيمة المضافة"),
        "table_percentage": ("T2", 5.0, "ضريبة جدول (نسبية)"),
        "table_fixed": ("T3", 0.0, "ضريبة جدول (ثابتة)"),
        "non_taxable": ("T4", 0.0, "غير خاضعة"),
        "free_zone": ("T5", 0.0, "مناطق حرة"),
        "exempt": ("T6", 0.0, "إعفاء"),
        "zero": ("Z1", 0.0, "نسبة صفرية"),
    },
    "SA": {
        "standard_vat": ("S", 15.0, "Standard rated"),
        "zero": ("Z", 0.0, "Zero rated"),
        "exempt": ("E", 0.0, "Exempt"),
        "non_taxable": ("O", 0.0, "Out of scope"),
    },
    "AE": {
        "standard_vat": ("S", 5.0, "Standard rated"),
        "zero": ("Z", 0.0, "Zero rated"),
        "exempt": ("E", 0.0, "Exempt"),
        "non_taxable": ("O", 0.0, "Out of scope"),
        "reverse_charge": ("RC", 5.0, "Reverse charge"),
    },
    "MA": {
        "standard_vat": ("TVA20", 20.0, "TVA 20%"),
        "reduced_10": ("TVA10", 10.0, "TVA 10%"),
        "zero": ("TVA0", 0.0, "Exonéré"),
        "exempt": ("EXON", 0.0, "Hors champ"),
        "non_taxable": ("EXON", 0.0, "Hors champ"),
    },
    "OM": {
        "standard_vat": ("S", 5.0, "Standard rated"),
        "zero": ("Z", 0.0, "Zero rated"),
        "exempt": ("E", 0.0, "Exempt"),
        "non_taxable": ("O", 0.0, "Out of scope"),
    },
}

PAYMENT_CODES: dict[str, dict[str, tuple[str, str]]] = {
    "EG": {
        "cash": ("1", "نقدي"),
        "credit": ("2", "آجل"),
        "bank_transfer": ("3", "تحويل بنكي"),
        "card": ("4", "بطاقة"),
        "cheque": ("5", "شيك"),
    },
    "SA": {"cash": ("10", "Cash"), "credit": ("30", "Credit"), "bank_transfer": ("42", "Bank transfer"), "card": ("48", "Card"), "cheque": ("20", "Cheque")},
    "AE": {"cash": ("10", "Cash"), "credit": ("30", "Credit"), "bank_transfer": ("42", "Bank transfer"), "card": ("48", "Card"), "cheque": ("20", "Cheque")},
    "MA": {"cash": ("01", "Espèces"), "credit": ("02", "Crédit"), "bank_transfer": ("03", "Virement"), "card": ("04", "Carte"), "cheque": ("05", "Chèque")},
    "OM": {"cash": ("10", "Cash"), "credit": ("30", "Credit"), "bank_transfer": ("42", "Bank transfer"), "card": ("48", "Card"), "cheque": ("20", "Cheque")},
}


def seed_defaults(session: Session, company_id: int, country: str) -> None:
    """Idempotently install the standard mapping tables for a company."""
    existing = {
        (r.kind, r.source)
        for r in session.scalars(select(MappingRule).where(MappingRule.company_id == company_id))
    }
    rows: list[MappingRule] = []
    for source, (target, label) in DEFAULT_UOM.items():
        if ("uom", source) not in existing:
            rows.append(MappingRule(company_id=company_id, kind="uom", source=source, target=target, label=label))
    for source, (target, _rate, label) in TAX_CODES.get(country, TAX_CODES["EG"]).items():
        if ("tax", source) not in existing:
            rows.append(MappingRule(company_id=company_id, kind="tax", source=source, target=target, label=label))
    for source, (target, label) in PAYMENT_CODES.get(country, PAYMENT_CODES["EG"]).items():
        if ("payment", source) not in existing:
            rows.append(MappingRule(company_id=company_id, kind="payment", source=source, target=target, label=label))
    session.add_all(rows)
    session.flush()


def resolve(session: Session, company_id: int, kind: str, source: str) -> str | None:
    rule = session.scalar(
        select(MappingRule).where(
            MappingRule.company_id == company_id,
            MappingRule.kind == kind,
            MappingRule.source == source,
            MappingRule.active.is_(True),
        )
    )
    return rule.target if rule else None


def reverse_resolve(session: Session, company_id: int, kind: str, target: str) -> str | None:
    rule = session.scalar(
        select(MappingRule).where(
            MappingRule.company_id == company_id,
            MappingRule.kind == kind,
            MappingRule.target == target,
            MappingRule.active.is_(True),
        )
    )
    return rule.source if rule else None


def tax_rate(country: str, tax_key: str) -> float:
    table = TAX_CODES.get(country, TAX_CODES["EG"])
    entry = table.get(tax_key)
    return entry[1] if entry else 0.0


def dump(session: Session, company_id: int) -> dict[str, list[dict]]:
    rules = session.scalars(
        select(MappingRule).where(MappingRule.company_id == company_id).order_by(MappingRule.kind, MappingRule.source)
    ).all()
    out: dict[str, list[dict]] = {"uom": [], "tax": [], "payment": []}
    for r in rules:
        out.setdefault(r.kind, []).append(
            {"id": r.id, "source": r.source, "target": r.target, "label": r.label, "active": r.active}
        )
    return out
