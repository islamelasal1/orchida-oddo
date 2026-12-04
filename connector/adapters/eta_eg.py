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
    # ETA: foreign-currency invoices carry amountSold + amountEGP + a mandatory
    # currencyExchangeRate (5 decimals). For EGP the rate is 0 and amounts equal.
    is_egp = canonical["currency"] == "EGP"
    fx_rate = 0.0 if is_egp else float(canonical.get("currency_exchange_rate") or 0)
    lines = []
    tax_totals: dict[str, float] = {}
    items_discount_total = 0.0
    for i, line in enumerate(canonical["lines"], start=1):
        code = canonical["_mapped"]["tax"][line["tax"]]
        uom = canonical["_mapped"]["uom"][line["uom"]]
        rate = mapping.tax_rate("EG", line["tax"])
        # ETA subType qualifies the tax type: V009 standard, V001/V002/V003/V004
        # for export/free-zone/exempt/non-taxable. Never V001 for a standard rate.
        subtype = mapping.tax_subtype("EG", line["tax"])
        gross = line["quantity"] * line["unit_price"]
        discount = gross * line.get("discount_pct", 0) / 100
        net = gross - discount
        tax_amount = round(net * rate / 100, 2)
        tax_totals[code] = round(tax_totals.get(code, 0.0) + tax_amount, 2)
        items_discount_total += discount
        lines.append(
            {
                "description": line["name"],
                "itemType": "EGS" if line.get("product_code", "").startswith("EG-") else "GS1",
                "itemCode": line.get("product_code", ""),
                "internalCode": line.get("internal_code", f"SKU-{i}"),
                "quantity": line["quantity"],
                # ETA invoice line field is "unitType" (UN/ECE Rec 20 code), not "unitCode".
                "unitType": uom,
                "unitValue": {
                    "currencySold": canonical["currency"],
                    "amountSold": round(line["unit_price"], 5),
                    "amountEGP": round(line["unit_price"] * fx_rate, 5) if fx_rate else round(line["unit_price"], 5),
                    "currencyExchangeRate": fx_rate,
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
                        "subType": subtype,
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
            # ETA issuer.address structure, filled from the company's registered
            # national address (provisioning / setup wizard). Orchida completes
            # any remaining branch master data from the ETA profile.
            "address": {
                "branchID": company.branch,
                "country": "EG",
                "governate": company.region or "",
                "regionCity": company.city or "",
                "street": company.street or "",
                "buildingNumber": company.building_number or "",
                "postalCode": company.postal_code or "",
            },
        },
        "receiver": {
            "type": buyer_type,
            "id": canonical["partner"].get("vat") or "",
            "name": canonical["partner"]["name"],
            "address": {
                "country": canonical["partner"].get("country", "EG"),
                "governate": canonical["partner"].get("region", ""),
                "regionCity": canonical["partner"].get("city", ""),
                "street": canonical["partner"].get("street") or canonical["partner"].get("address", ""),
                "buildingNumber": canonical["partner"].get("building_number", ""),
                "postalCode": canonical["partner"].get("postal_code", ""),
            },
        },
        "documentType": "C" if canonical["doc_type"] == "credit_note" else "I",
        "documentTypeVersion": "1.0",
        "dateTimeIssued": datetime.fromisoformat(canonical["issue_date"]).replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "taxpayerActivityCode": company.activity_code,
        "internalID": canonical["name"],
        "purchaseOrderReference": canonical.get("purchase_order", ""),
        "payment": {
            "bankName": "",
            "terms": canonical.get("due_date", ""),
            # ETA v1.0 payment has no method code; the mapped method is carried
            # as an extension for Orchida (spec figure 1 payment-method mapping).
            "method": canonical["_mapped"]["payment"],
        },
        "delivery": {
            "approach": "", "packaging": "",
            "dateValidity": canonical.get("delivery_date", ""),
            "grossWeight": float(canonical.get("gross_weight") or 0),
            "netWeight": float(canonical.get("net_weight") or 0),
        },
        "invoiceLines": lines,
        # totalSalesAmount = sum of line salesTotal (gross, before discount);
        # netAmount = totalSalesAmount - totalDiscountAmount.
        "totalSalesAmount": round(sum(l["quantity"] * l["unit_price"] for l in canonical["lines"]), 2),
        "totalDiscountAmount": round(
            sum(l["quantity"] * l["unit_price"] * l.get("discount_pct", 0) / 100 for l in canonical["lines"]), 2
        ),
        "netAmount": canonical["amount_untaxed"],
        "taxTotals": [{"taxType": k, "amount": v} for k, v in tax_totals.items()],
        "totalAmount": canonical["amount_total"],
        "extraDiscountAmount": 0,
        # ETA: totalItemsDiscountAmount = Σ line itemsDiscount; totalDiscountAmount
        # = totalItemsDiscountAmount + extraDiscountAmount.
        "totalItemsDiscountAmount": round(items_discount_total, 2),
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
