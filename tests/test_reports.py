from datetime import date

from connector import orchestrator, reports
from connector.models import Company
from conftest import drain_jobs, invoice_payload


def seed_docs(env, company_id):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        orchestrator.create_outbound(s, env.ctx, c, invoice_payload(odoo_id=501, name="R/001"))
        orchestrator.create_outbound(s, env.ctx, c, invoice_payload(odoo_id=502, name="R/002", move_type="out_refund"))
        bad = invoice_payload(odoo_id=503, name="R/003")
        bad["partner"] = {**bad["partner"], "odoo_id": 999, "vat": ""}  # unknown partner → stays DLQ
        orchestrator.create_outbound(s, env.ctx, c, bad)  # dead-letter: excluded by default
        s.commit()
    drain_jobs(env)


def test_report_rows_totals_and_credit_note_sign(env, company):
    seed_docs(env, company["id"])
    today = date.today().isoformat()
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        rep = reports.generate(s, env.ctx, c, today, today)
    assert rep["summary"]["count"] == 2  # accepted invoice + credit note, DLQ excluded
    by_name = {r["invoice_number"]: r for r in rep["rows"]}
    assert by_name["R/001"]["net_amount"] == 2800.0  # 2*1000*0.9 + 5*200
    assert by_name["R/001"]["tax_amount"] == 392.0  # 14%
    assert by_name["R/002"]["net_amount"] == -2800.0  # credit note reduces the period
    assert rep["summary"]["net"] == 0.0
    assert rep["summary"]["by_code"]["T1"] == 0.0
    assert "tax_T1" in rep["columns"]
    assert by_name["R/001"]["tax_T1"] == 392.0


def test_report_all_states_includes_dlq(env, company):
    seed_docs(env, company["id"])
    today = date.today().isoformat()
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        rep = reports.generate(s, env.ctx, c, today, today, include_all_states=True)
    assert rep["summary"]["count"] == 3


def test_csv_export_bom_and_totals(env, company):
    seed_docs(env, company["id"])
    today = date.today().isoformat()
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        rep = reports.generate(s, env.ctx, c, today, today)
    csv_text = reports.to_csv(rep)
    assert csv_text.startswith("\ufeff")  # Excel Arabic BOM
    assert "TOTAL / الإجمالي" in csv_text
    assert "invoice_number" in csv_text.splitlines()[0]
    assert "R/001" in csv_text and "R/002" in csv_text


def test_period_filtering(env, company):
    seed_docs(env, company["id"])
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        rep = reports.generate(s, env.ctx, c, "2020-01-01", "2020-12-31")
    assert rep["summary"]["count"] == 0
