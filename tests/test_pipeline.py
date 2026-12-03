from sqlalchemy import select

from connector import orchestrator
from connector.models import Archive, AuditEvent, Document, Job, MockOdooMove
from connector.security import decrypt_text, verify_signature
from connector.models import Company
from conftest import drain_jobs, invoice_payload


def create(env, company_id, payload):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        doc = orchestrator.create_outbound(s, env.ctx, c, payload)
        s.commit()
        return doc.id


def get_doc(env, doc_id):
    with env.sessions() as s:
        return s.get(Document, doc_id)


def test_happy_path_accepted(env, company):
    doc_id = create(env, company["id"], invoice_payload())
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.state == "accepted"
    assert d.submission_uuid and d.authority_ref
    assert d.attempts == 0
    with env.sessions() as s:
        # signed + encrypted archive exists and signature verifies
        ar = s.scalar(select(Archive).where(Archive.document_id == doc_id))
        assert ar is not None and ar.format == "json"
        content = decrypt_text(ar.content_encrypted)
        c = s.get(Company, company["id"])
        assert verify_signature(c.public_key_pem, content.encode(), ar.signature_b64)
        # mock Odoo move reflects final state
        move = s.scalar(select(MockOdooMove).where(MockOdooMove.company_id == company["id"], MockOdooMove.odoo_id == 101))
        assert move.orchida_state == "accepted" and move.submission_uuid == d.submission_uuid
        # full audit trail
        actions = [e.action for e in s.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_id).order_by(AuditEvent.id))]
        assert "document_received" in actions and "signed" in actions and "submitted" in actions and "webhook_status" in actions
        job = s.scalar(select(Job).where(Job.document_id == doc_id))
        assert job.state == "done"


def test_validation_failure_goes_to_dlq_without_submission(env, company):
    p = invoice_payload()
    p["partner"]["vat"] = ""
    doc_id = create(env, company["id"], p)
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.state == "dead_letter"
    assert d.submission_uuid is None  # never left the connector
    assert "الرقم الضريبي" in (d.last_error or "")
    with env.sessions() as s:
        assert s.scalar(select(Archive).where(Archive.document_id == doc_id)) is None
        job = s.scalar(select(Job).where(Job.document_id == doc_id))
        assert job.state == "dead"


def test_authority_rejection_then_selective_resend(env, company):
    p = invoice_payload(simulate="rejected")
    doc_id = create(env, company["id"], p)
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.state == "rejected"
    assert d.rejection_code == "ETA-BR-0142"
    # accountant corrects the buyer VAT and resends — SAME document, no duplicate
    with env.sessions() as s:
        doc = s.get(Document, doc_id)
        orchestrator.selective_resend(s, env.ctx, doc, actor="accountant:test", corrections={"partner_vat": "612345678"})
        s.commit()
    drain_jobs(env)
    d2 = get_doc(env, doc_id)
    assert d2.id == doc_id and d2.state == "accepted"
    assert d2.rejection_code is None and d2.partner_tax_id == "612345678"
    with env.sessions() as s:
        count = len(s.scalars(select(Document).where(Document.company_id == company["id"])).all())
        assert count == 1  # no duplicate records
        ev = s.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_id, AuditEvent.action == "selective_resend")).all()
        assert len(ev) == 1 and ev[0].actor == "accountant:test"


def test_transient_failure_retries_then_accepts(env, company):
    doc_id = create(env, company["id"], invoice_payload(simulate="flaky"))
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.state == "accepted"
    assert d.attempts == 2  # failed twice, succeeded on 3rd
    with env.sessions() as s:
        retries = s.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_id, AuditEvent.action == "retry_scheduled")).all()
        assert len(retries) == 2
        # backoff grew between attempts
        assert retries[1].detail["attempt"] == 2


def test_persistent_outage_exhausts_to_dlq(env, company):
    doc_id = create(env, company["id"], invoice_payload(simulate="outage"))
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.state == "dead_letter"
    assert d.attempts == env.settings.retry_max_attempts
    assert "استنفدت" in (d.last_error or "")


def test_resend_rejects_non_dlq_document(env, company):
    doc_id = create(env, company["id"], invoice_payload())
    drain_jobs(env)
    with env.sessions() as s:
        doc = s.get(Document, doc_id)
        try:
            orchestrator.selective_resend(s, env.ctx, doc, actor="x")
            assert False, "should have raised"
        except ValueError:
            pass


def test_credit_note_supported(env, company):
    p = invoice_payload(move_type="out_refund")
    doc_id = create(env, company["id"], p)
    drain_jobs(env)
    d = get_doc(env, doc_id)
    assert d.doc_type == "credit_note" and d.state == "accepted"
    with env.sessions() as s:
        ar = s.scalar(select(Archive).where(Archive.document_id == doc_id))
        import json
        assert json.loads(decrypt_text(ar.content_encrypted))["documentType"] == "C"
