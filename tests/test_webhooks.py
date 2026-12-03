import json
import time

import pytest
from sqlalchemy import select

from connector import orchestrator
from connector.models import Company, Document, WebhookDelivery
from connector.security import decrypt_text, webhook_signature
from connector.webhooks import WebhookError, process_delivery
from conftest import drain_jobs, invoice_payload


def submitted_doc(env, company_id):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload(simulate="ok"))
        s.commit()
        doc_id = doc.id
    drain_jobs(env)
    return doc_id


def deliver(env, company_id, event, sig=None, ts=None, secret=None):
    body = json.dumps(event, ensure_ascii=False).encode()
    ts = ts or str(int(time.time()))
    with env.sessions() as s:
        c = s.get(Company, company_id)
        secret = secret if secret is not None else decrypt_text(c.webhook_secret)
        sig = sig if sig is not None else webhook_signature(secret, ts, body)
        try:
            res = process_delivery(s, env.ctx, c, body, sig, ts)
            s.commit()
            return res
        except WebhookError:
            s.commit()
            raise


def test_invalid_signature_rejected_and_logged(env, company):
    doc_id = submitted_doc(env, company["id"])
    with env.sessions() as s:
        sub = s.get(Document, doc_id).submission_uuid
    with pytest.raises(WebhookError):
        deliver(env, company["id"], {"type": "document.status", "submission_uuid": sub, "status": "accepted"}, sig="forged")
    with env.sessions() as s:
        d = s.scalar(select(WebhookDelivery).order_by(WebhookDelivery.id.desc()))
        assert d.signature_valid is False and d.processed is False
        assert s.get(Document, doc_id).state == "accepted"  # unchanged by the forged call


def test_stale_timestamp_rejected(env, company):
    with pytest.raises(WebhookError):
        deliver(env, company["id"], {"type": "alert", "message": "x"}, ts=str(int(time.time()) - 4000))


def test_duplicate_status_idempotent(env, company):
    doc_id = submitted_doc(env, company["id"])
    with env.sessions() as s:
        sub = s.get(Document, doc_id).submission_uuid
    res = deliver(env, company["id"], {"type": "document.status", "submission_uuid": sub, "status": "accepted"})
    assert res.get("duplicate") is True
    with env.sessions() as s:
        assert s.get(Document, doc_id).state == "accepted"


def test_unknown_submission(env, company):
    with pytest.raises(WebhookError):
        deliver(env, company["id"], {"type": "document.status", "submission_uuid": "nope", "status": "accepted"})


def test_alert_recorded(env, company):
    deliver(env, company["id"], {"type": "alert", "message": "شهادة على وشك الانتهاء", "message_en": "cert expiring"})
    from connector.models import AuditEvent
    with env.sessions() as s:
        ev = s.scalar(select(AuditEvent).where(AuditEvent.action == "alert").order_by(AuditEvent.id.desc()))
        assert ev.detail["message"] == "شهادة على وشك الانتهاء"
