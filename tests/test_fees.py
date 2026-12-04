"""Document-level fees/charges (spec figure 1) flow through the whole pipeline."""
from sqlalchemy import select

from connector import orchestrator
from connector.models import Archive, Company, Document
from conftest import drain_jobs, invoice_payload


def test_fees_become_tagged_lines_and_totals(env, company):
    p = invoice_payload(odoo_id=701)
    p["fees"] = [{"name": "رسوم توصيل", "amount": 50.0}, {"name": "رسوم خدمة", "amount": 30.0, "tax": "zero"}]
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, p)
        s.commit()
        doc_id = doc.id
    drain_jobs(env)
    with env.sessions() as s:
        d = s.get(Document, doc_id)
        assert d.state == "accepted"
        # base net 2800 + fees 80 = 2880; tax = 392 + 7 (14% of 50) = 399
        assert d.amount_untaxed == 2880.0
        assert d.amount_tax == 399.0
        assert d.amount_total == 3279.0
        fees = [l for l in d.payload.get("fees", [])]
        assert len(fees) == 2
        # the archived envelope carries the fee lines for the authority
        env_arc = s.scalar(select(Archive).where(Archive.document_id == doc_id))
        assert env_arc is not None


def test_fees_appear_in_authority_envelope(env, company):
    from connector.security import decrypt_text

    p = invoice_payload(odoo_id=702)
    p["fees"] = [{"name": "رسوم توصيل", "amount": 50.0}]
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, p)
        s.commit()
        doc_id = doc.id
    drain_jobs(env)
    with env.sessions() as s:
        arc = s.scalar(select(Archive).where(Archive.document_id == doc_id))
        envelope = decrypt_text(arc.content_encrypted)  # EG adapter → JSON text
        assert "رسوم توصيل" in envelope
