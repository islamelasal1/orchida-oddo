"""Shared transform for UBL-based adapters."""
from __future__ import annotations

from .. import mapping
from .ubl import build_ubl


def ubl_transform(country: str):
    def transform(canonical: dict, company, session=None) -> str:
        mapped_lines = []
        for line in canonical["lines"]:
            gross = line["quantity"] * line["unit_price"]
            discount = gross * line.get("discount_pct", 0) / 100
            net = round(gross - discount, 2)
            rate = mapping.tax_rate(country, line["tax"])
            mapped_lines.append(
                {
                    "name": line["name"],
                    "product_code": line.get("product_code", ""),
                    "quantity": line["quantity"],
                    "unit_price": line["unit_price"],
                    "uom_code": canonical["_mapped"]["uom"][line["uom"]],
                    "tax_code": canonical["_mapped"]["tax"][line["tax"]],
                    "tax_rate": rate,
                    "net": net,
                    "tax_amount": round(net * rate / 100, 2),
                    "discount_pct": line.get("discount_pct", 0),
                    "discount_amount": round(discount, 2),
                }
            )
        return build_ubl(canonical, company, mapped_lines, canonical["_mapped"]["payment"])

    return transform
