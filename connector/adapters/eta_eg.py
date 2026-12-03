"""Egypt — ETA e-invoicing (JSON document envelope, v1.0-style).

The envelope mirrors the ETA document structure (issuer / receiver /
invoiceLines / taxTotals...). Field-level production schemas are delivered by
the Orchida platform per SDK version; this transformer produces the canonical
ETA-shaped payload that Orchida signs & submits.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .. import mapping
from .base import PlatformAdapter, register


def transform(canonical: dict, company, session=None) -> str:
    buyer_type = {"business": "B", "person": "P", "foreign": "F"}.get(canonical["partner"].get("type", "business"), "B")
    lines = []
    tax_totals: dict[str, float] = {}
    for i, line in enumerate(canonical["lines"], start=1):
        code = canonical["_mapped"]["tax"][line["tax"]]
        uom = canonical["_mapped"]["uom"][line["uom"]]
        rate = mapping.tax_rate("EG", line["tax"])
        gross = line["quantity"] * line["unit_price"]
        discount = gross * line.get("discount_pct", 0) / 100
        net = gross - discount
        tax_amount = round(net * rate / 100, 2)
        tax_totals[code] = round(tax_totals.get(code, 0.0) + tax_amount, 2)
        lines.append(
            {
                "description": line["name"],
                "itemType": "EGS" if line.get("product_code", "").startswith("EG-") else "GS1",
                "itemCode": line.get("product_code", ""),
                "internalCode": line.get("internal_code", f"SKU-{i}"),
                "quantity": line["quantity"],
                "unitCode": uom,
                "unitValue": {
                    "currencySold": canonical["currency"],
                    "amountEGP": round(line["unit_price"], 5),
                    "currencyExchangeRate": 0,
                },
                "salesTotal": round(gross, 2),
                "total": round(net + tax_amount, 2),
                "valueDifference": 0,
                "totalTaxableFees": 0,
                "netTotal": round(net, 2),
                "itemsDiscount": round(discount, 2),
                "discount": {"rate": line.get("discount_pct", 0), "amount": round(discount, 2)},
                "taxableItems": [
                    {
                        "taxType": code,
                        "amount": tax_amount,
                        "subType": "V001" if rate > 0 else "V000",
                        "rate": rate,
                    }
                ],
            }
        )
    doc = {
        "issuer": {
            "type": "B",
            "id": company.tax_registration_number,
            "name": company.legal_name or company.name,
            "branchID": company.branch,
            "country": "EG",
            "activityCode": company.activity_code,
        },
        "receiver": {
            "type": buyer_type,
            "id": canonical["partner"].get("vat") or "",
            "name": canonical["partner"]["name"],
            "country": canonical["partner"].get("country", "EG"),
            "address": canonical["partner"].get("address", ""),
        },
        "documentType": "C" if canonical["doc_type"] == "credit_note" else "I",
        "documentTypeVersion": "1.0",
        "dateTimeIssued": datetime.fromisoformat(canonical["issue_date"]).replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "taxpayerActivityCode": company.activity_code,
        "internalID": canonical["name"],
        "purchaseOrderReference": canonical.get("purchase_order", ""),
        "payment": {
            "bankName": "",
            "term": canonical.get("due_date", ""),
            "method": canonical["_mapped"]["payment"],
        },
        "delivery": {"approach": "", "packaging": "", "dateValidity": "", "grossWeight": 0, "netWeight": 0},
        "invoiceLines": lines,
        "totalSalesAmount": canonical["amount_untaxed"],
        "totalDiscountAmount": round(
            sum(l["quantity"] * l["unit_price"] * l.get("discount_pct", 0) / 100 for l in canonical["lines"]), 2
        ),
        "netAmount": canonical["amount_untaxed"],
        "taxTotals": [{"taxType": k, "amount": v} for k, v in tax_totals.items()],
        "totalAmount": canonical["amount_total"],
        "extraDiscountAmount": 0,
        "totalItemsDiscountAmount": 0,
    }
    return json.dumps(doc, ensure_ascii=False, sort_keys=True)


register(
    PlatformAdapter(
        key="eta_eg",
        country="EG",
        authority="ETA",
        name_ar="هيئة الضرائب المصرية — الفاتورة الإلكترونية",
        name_en="Egyptian Tax Authority — e-Invoice",
        format="json",
        currency="EGP",
        transform=transform,
        extra_rules=["buyer_tax_threshold_500", "egs_gs1_item_codes"],
    )
)
