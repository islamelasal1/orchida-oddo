from sqlalchemy import select

from connector import orchestrator
from connector.models import Batch, Company, Document, Notification
from conftest import drain_jobs, invoice_payload


def test_batch_lifecycle_and_completion_notification(env, company):
    payloads = [
        invoice_payload(odoo_id=301, name="B/001"),
        invoice_payload(odoo_id=302, name="B/002"),
        invoice_payload(odoo_id=303, name="B/003", simulate="rejected"),
    ]
    invalid = invoice_payload(odoo_id=304, name="B/004")
    invalid["partner"] = {**invalid["partner"], "odoo_id": 999, "vat": ""}  # unknown partner, no profile VAT to backfill
    payloads.append(invalid)
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        batch = orchestrator.create_batch(s, env.ctx, c, payloads, label="إغلاق الشهر")
        s.commit()
        batch_id = batch.id
    drain_jobs(env)
    with env.sessions() as s:
        b = s.get(Batch, batch_id)
        assert b.completed_at is not None
        docs = s.scalars(select(Document).where(Document.batch_id == batch_id)).all()
        assert len(docs) == 4
        states = sorted(d.state for d in docs)
        assert states == ["accepted", "accepted", "dead_letter", "rejected"]
        n = s.scalar(select(Notification).where(Notification.event_type == "batch_completed"))
        assert n is not None
        assert "4" in n.body and "2" in n.body  # total 4, accepted 2


def test_batch_not_complete_while_pending(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        batch = orchestrator.create_batch(s, env.ctx, c, [invoice_payload(odoo_id=401)], label="x")
        s.commit()
        batch_id = batch.id
    with env.sessions() as s:
        assert s.get(Batch, batch_id).completed_at is None
