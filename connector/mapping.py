"""Data mapping engine — Odoo internals -> standard tax codes, per company.

Spec: "Data governance & mapping engine" — precise mapping of payment methods,
tax category codes, UoM -> UnitCodes (e.g. EA) without touching the inventory
structure. All tables are per-company and editable at runtime (dashboard/API).
"""
from __future__ import annotations

import math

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
    # Egypt ETA: a single VAT type T1 carries the standard rate AND the
    # zero/exempt/non-taxable/free-zone cases via subTypes (V001..V004).
    # T4 = withholding tax (WHT), T5/T6 = stamping tax — NOT exemption codes.
    # Verified against sdk.invoicing.eta.gov.eg/codes/tax-types/.
    "EG": {
        "standard_vat": ("T1", 14.0, "ضريبة القيمة المضافة"),
        # 5% on machinery/equipment/medical devices used in production
        # (VAT Law 67/2016 art.3, amended by Law 149/2026); subType V010.
        "reduced_5": ("T1", 5.0, "ضريبة 5% — آلات ومعدات وأجهزة طبية للإنتاج"),
        "table_percentage": ("T2", 5.0, "ضريبة جدول (نسبية)"),
        "table_fixed": ("T3", 0.0, "ضريبة جدول (ثابتة)"),
        "non_taxable": ("T1", 0.0, "غير خاضعة (T1/V004)"),
        "free_zone": ("T1", 0.0, "مناطق حرة (T1/V002)"),
        "exempt": ("T1", 0.0, "إعفاء (T1/V003)"),
        "zero": ("T1", 0.0, "نسبة صفرية / تصدير (T1/V001)"),
        "withholding": ("T4", 1.0, "خصم تحت حساب الضريبة"),
        "stamp_percentage": ("T5", 0.0, "ضريبة دمغة (نسبية)"),
        "stamp_fixed": ("T6", 0.0, "ضريبة دمغة (ثابتة)"),
        # Sector-specific levies — the rate varies by venue/product, so it is
        # supplied per line via `tax_rate` (defaults to 0 until configured).
        "entertainment": ("T7", 0.0, "ضريبة الملاهي"),
        "resource_fee": ("T8", 0.0, "رسم تنمية الموارد"),
        "service_charge": ("T9", 0.0, "رسم الخدمة"),
        "municipality_fee": ("T10", 0.0, "رسم المحليات"),
    },
    "SA": {
        "standard_vat": ("S", 15.0, "Standard rated"),
        "zero": ("Z", 0.0, "Zero rated"),
        "exempt": ("E", 0.0, "Exempt"),
        "non_taxable": ("O", 0.0, "Out of scope"),
    },
    # UAE PINT AE tax category codes: S/Z/E/AE (reverse charge)/O/N (margin).
    # Verified against the MoF PINT AE data dictionary (BR-AE tax category rules).
    "AE": {
        "standard_vat": ("S", 5.0, "Standard rated"),
        "zero": ("Z", 0.0, "Zero rated"),
        "exempt": ("E", 0.0, "Exempt"),
        "non_taxable": ("O", 0.0, "Out of scope"),
        "reverse_charge": ("AE", 5.0, "Reverse charge"),
        "margin": ("N", 0.0, "Margin scheme"),
    },
    # Morocco UBL uses UNCL5305 tax category codes (S/Z/E/O), not local TVA
    # labels — the rate distinguishes 20% from 10%. Guidance-only until the
    # DGI implementing decree publishes the national profile.
    "MA": {
        "standard_vat": ("S", 20.0, "TVA 20%"),
        "reduced_10": ("S", 10.0, "TVA 10%"),
        "zero": ("Z", 0.0, "Taux zéro / export"),
        "exempt": ("E", 0.0, "Exonéré"),
        "non_taxable": ("O", 0.0, "Hors champ"),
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
    # UNCL4461 payment means codes (same subset as SA/AE/OM UBL profiles).
    "MA": {"cash": ("10", "Espèces"), "credit": ("30", "Crédit"), "bank_transfer": ("42", "Virement"), "card": ("48", "Carte"), "cheque": ("20", "Chèque")},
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
    return len(rows)


def backfill_defaults(session: Session) -> int:
    """Idempotently backfill newly-added default mapping keys for existing
    companies (e.g. new EG tax types added after the company was provisioned).
    Returns the number of new rows installed across all companies."""
    from .models import Company

    added = 0
    for company in list(session.scalars(select(Company))):
        added += seed_defaults(session, company.id, company.country_code)
    return added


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


def line_rate(country: str, line: dict) -> float:
    """Effective tax rate for a line.

    A per-line `tax_rate` override wins over the country rate table. This lets
    schedule tax (T2), sector levies (T7/T9/T10) and any product-specific rate
    carry their actual percentage, which varies by product/venue rather than
    being a single national rate.
    """
    override = line.get("tax_rate")
    if override is not None:
        try:
            rate = float(override)
            if math.isfinite(rate) and 0 <= rate <= 999:
                return rate
        except (TypeError, ValueError):
            pass
    # Normalization must remain finite even for malformed input; validation
    # rejects invalid overrides before any envelope is sent.
    return tax_rate(country, line.get("tax", "standard_vat"))


# Egypt ETA tax subTypes (the exemption/rate qualifier within a tax type).
# V009 = General Item sales (standard 14%); V001 = Export (zero); V002 = free
# areas; V003 = exempt; V004 = non-taxable. Table taxes use Tbl01/Tbl02.
# Source: sdk.invoicing.eta.gov.eg/codes/tax-types/.
EG_TAX_SUBTYPE: dict[str, str] = {
    "standard_vat": "V009",
    "reduced_5": "V010",  # "Other Rates" — the 5% production-machinery exception
    "zero": "V001",
    "free_zone": "V002",
    "exempt": "V003",
    "non_taxable": "V004",
    "table_percentage": "Tbl01",
    "table_fixed": "Tbl02",
    "withholding": "W004",
    "stamp_percentage": "ST01",
    "stamp_fixed": "ST02",
    "entertainment": "Ent01",
    "resource_fee": "RD01",
    "service_charge": "SC01",
    "municipality_fee": "Mn01",
}


def tax_subtype(country: str, tax_key: str) -> str:
    """Authority subType for a semantic tax key (Egypt only for now).

    Returns "" for tax keys without a defined subtype.
    """
    if country == "EG":
        return EG_TAX_SUBTYPE.get(tax_key, "")
    return ""


# Legal minimum archive retention per jurisdiction (years). The connector keeps
# the signed envelope at least this long; the global default can extend it.
#   Morocco DGI: 10 years (Art. 211 CGI). Oman OTA: 10 years (movable property).
#   Egypt/UAE/KSA: covered by the 7-year default (exceeds their 5–6y minima).
RETENTION_YEARS: dict[str, int] = {"MA": 10, "OM": 10}


def retention_years(country: str, default: int = 7) -> int:
    return max(default, RETENTION_YEARS.get(country, 0))


def correct_legacy_codes(session: Session) -> int:
    """Correct legacy default mapping codes on existing companies (idempotent).

    Earlier releases seeded EG exemption keys to T4/T5/T6/Z1, AE reverse charge
    to RC, and MA local TVA labels / 01–05 payment codes. The authority-correct
    codes are T1 (EG exemptions, subType differentiates), AE (UAE reverse
    charge) and UNCL5305/UNCL4461 for MA UBL. Only rows still holding the old
    default are touched, so genuine custom mappings are preserved.
    """
    from .models import Company

    legacy = {
        "EG": {"tax": {"non_taxable": ("T4", "T1"), "free_zone": ("T5", "T1"),
                       "exempt": ("T6", "T1"), "zero": ("Z1", "T1")}},
        "AE": {"tax": {"reverse_charge": ("RC", "AE")}},
        "MA": {
            "tax": {"standard_vat": ("TVA20", "S"), "reduced_10": ("TVA10", "S"),
                    "zero": ("TVA0", "Z"), "exempt": ("EXON", "E"), "non_taxable": ("EXON", "O")},
            "payment": {"cash": ("01", "10"), "credit": ("02", "30"),
                        "bank_transfer": ("03", "42"), "card": ("04", "48"), "cheque": ("05", "20")},
        },
    }
    fixes = 0
    for company in session.scalars(select(Company)):
        country_fixes = legacy.get(company.country_code)
        if not country_fixes:
            continue
        for kind, sources in country_fixes.items():
            for source, (old, new) in sources.items():
                rule = session.scalar(
                    select(MappingRule).where(
                        MappingRule.company_id == company.id,
                        MappingRule.kind == kind,
                        MappingRule.source == source,
                        MappingRule.target == old,
                    )
                )
                if rule:
                    rule.target = new
                    fixes += 1
    session.flush()
    return fixes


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
