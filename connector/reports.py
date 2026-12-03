"""Exportable tax reports (roadmap item — now implemented).

Periodic or on-demand report sets aligned with each authority's filing/audit
columns, exportable as CSV (Excel-friendly UTF-8 BOM, Arabic intact) or JSON.
Amounts come from the live tax engine breakdown, statuses from the connector.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import tax_engines
from .models import Company, Document
from .orchestrator import normalize

BASE_COLUMNS = [
    "invoice_number", "issue_date", "document_type", "status", "buyer_name", "buyer_tax_id",
    "currency", "net_amount", "discount_amount", "tax_amount", "gross_amount",
    "submission_uuid", "authority_ref",
]

COUNTRY_TAX_COLUMNS = {
    "EG": ["T1", "T2", "T3", "T4", "T5", "T6", "Z1"],
    "SA": ["S", "Z", "E", "O"],
    "AE": ["S", "Z", "E", "O", "RC"],
    "MA": ["TVA20", "TVA10", "TVA0", "EXON"],
    "OM": ["S", "Z", "E", "O"],
}

DOC_TYPE_CODE = {"invoice": "I", "credit_note": "C", "supplier_invoice": "S"}


def generate(session: Session, ctx, company: Company, date_from: str, date_to: str,
             direction: str = "outbound", include_all_states: bool = False) -> dict:
    stmt = (
        select(Document)
        .where(
            Document.company_id == company.id,
            Document.direction == direction,
            Document.issue_date >= date_from,
            Document.issue_date <= date_to,
        )
        .order_by(Document.issue_date, Document.name)
    )
    if not include_all_states:
        stmt = stmt.where(Document.state.in_(["accepted", "synced", "submitted"]))
    docs = session.scalars(stmt).all()
    tax_cols = COUNTRY_TAX_COLUMNS.get(company.country_code, [])
    rows = []
    summary = {"count": 0, "net": 0.0, "tax": 0.0, "gross": 0.0, "discount": 0.0,
               "by_code": {}, "by_status": {}, "currency": company.currency}
    for d in docs:
        canonical, _ = normalize(company, d.payload or {})
        breakdown = tax_engines.compute_local(company, canonical)
        # Credit notes reduce the period totals (authority filing convention)
        sign = -1 if d.doc_type == "credit_note" else 1
        row = {
            "invoice_number": d.name,
            "issue_date": d.issue_date,
            "document_type": DOC_TYPE_CODE.get(d.doc_type, "I"),
            "status": d.state,
            "buyer_name": d.partner_name,
            "buyer_tax_id": d.partner_tax_id,
            "currency": d.currency,
            "net_amount": round(sign * breakdown["net_total"], 2),
            "discount_amount": round(sign * breakdown["discount_total"], 2),
            "tax_amount": round(sign * breakdown["tax_total"], 2),
            "gross_amount": round(sign * breakdown["gross_total"], 2),
            "submission_uuid": d.submission_uuid or "",
            "authority_ref": d.authority_ref or "",
        }
        per_code = {t["code"]: t["tax"] for t in breakdown["totals_by_code"]}
        for code in tax_cols:
            row[f"tax_{code}"] = round(sign * per_code.get(code, 0.0), 2)
        rows.append(row)
        summary["count"] += 1
        summary["net"] = round(summary["net"] + row["net_amount"], 2)
        summary["tax"] = round(summary["tax"] + row["tax_amount"], 2)
        summary["gross"] = round(summary["gross"] + row["gross_amount"], 2)
        summary["discount"] = round(summary["discount"] + row["discount_amount"], 2)
        summary["by_status"][d.state] = summary["by_status"].get(d.state, 0) + 1
        for code, amount in per_code.items():
            summary["by_code"][code] = round(summary["by_code"].get(code, 0.0) + sign * amount, 2)
    columns = BASE_COLUMNS + [f"tax_{c}" for c in tax_cols]
    return {
        "company": {"id": company.id, "code": company.code, "name": company.name,
                    "country": company.country_code, "tax_registration_number": company.tax_registration_number},
        "period": {"from": date_from, "to": date_to},
        "direction": direction,
        "engine": tax_engines.ENGINE_VERSION,
        "columns": columns,
        "rows": rows,
        "summary": summary,
        "generated_at": date.today().isoformat(),
    }


def to_csv(report: dict) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=report["columns"], extrasaction="ignore")
    writer.writeheader()
    for row in report["rows"]:
        writer.writerow(row)
    # Totals row for filing convenience
    totals = {c: "" for c in report["columns"]}
    totals["invoice_number"] = "TOTAL / الإجمالي"
    totals["net_amount"] = report["summary"]["net"]
    totals["discount_amount"] = report["summary"]["discount"]
    totals["tax_amount"] = report["summary"]["tax"]
    totals["gross_amount"] = report["summary"]["gross"]
    for code, amount in report["summary"]["by_code"].items():
        key = f"tax_{code}"
        if key in totals:
            totals[key] = amount
    writer.writerow(totals)
    return "\ufeff" + buf.getvalue()  # BOM so Excel opens Arabic correctly


def to_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
