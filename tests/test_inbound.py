from sqlalchemy import select

from connector.models import Document, MockOdooMove
from connector.webhooks import deliver_local
from conftest import drain_jobs


def supplier_event(**kw):
    base = {
        "type": "supplier_invoice",
        "payload": {
            "name": "SUP-2026-0042",
            "issue_date": "2026-12-01",
            "currency": "EGP",
            "payment_code": "2",
            "partner": {"name": "المورد التقني", "vat": "300125478912"},
            "lines": [
                {"name": "خدمة منصة", "uom_code": "EA", "quantity": 1, "unit_price": 5000, "tax_code": "T1", "tax_rate": 14},
                {"name": "ورق حراري", "uom_code": "BX", "quantity": 10, "unit_price": 100, "tax_code": "T1", "tax_rate": 14},
            ],
            "amount_untaxed": 6000, "amount_tax": 840, "amount_total": 6840,
        },
    }
    base.update(kw)
    return base


def test_supplier_invoice_creates_draft_vendor_bill(env, company):
    deliver_local(env.ctx, company["id"], supplier_event())
    drain_jobs(env)
    with env.sessions() as s:
        doc = s.scalar(select(Document).where(Document.direction == "inbound"))
        assert doc.state == "bill_created"
        assert doc.odoo_id is not None
        move = s.scalar(select(MockOdooMove).where(MockOdooMove.company_id == company["id"], MockOdooMove.odoo_id == doc.odoo_id))
        assert move.state == "draft" and move.move_type == "in_invoice"
        assert move.amount_total == 6840


def test_inbound_reverse_mapping(env, company):
    deliver_local(env.ctx, company["id"], supplier_event())
    drain_jobs(env)
    with env.sessions() as s:
        doc = s.scalar(select(Document).where(Document.direction == "inbound"))
        events = [e for e in doc.events if e.action == "vendor_bill_created"]
        assert events and events[0].detail["lines"] == 2


def test_empty_supplier_invoice_dead_letters(env, company):
    ev = supplier_event()
    ev["payload"]["lines"] = []
    deliver_local(env.ctx, company["id"], ev)
    drain_jobs(env)
    with env.sessions() as s:
        doc = s.scalar(select(Document).where(Document.direction == "inbound"))
        assert doc.state == "dead_letter"
        assert "بدون بنود" in doc.last_error
