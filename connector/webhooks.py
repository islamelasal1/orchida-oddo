"""Webhook ingestion — Orchida pushes status updates; no polling.

Every delivery is HMAC-SHA256 verified with the company's shared secret and a
timestamp window (replay protection), logged, then applied idempotently.
"""
from __future__ import annotations

import json
import logging
import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit
from .models import Company, Document, WebhookDelivery
from .security import decrypt_text, verify_webhook_signature, webhook_signature
from .state import DocState, InvalidTransition, transition

log = logging.getLogger("orchida.webhooks")


class WebhookError(Exception):
    pass


def process_delivery(session: Session, ctx, company: Company, body: bytes, signature: str, timestamp: str) -> dict:
    """Verify + log + apply one webhook delivery. Caller commits."""
    from .context import current_session

    if current_session.get() is None:
        current_session.set(session)
    secret = decrypt_text(company.webhook_secret) if company.webhook_secret else ""
    valid = verify_webhook_signature(secret, timestamp, body, signature, ctx.settings.webhook_max_skew_seconds)
    delivery = WebhookDelivery(company_id=company.id, signature_valid=valid)
    session.add(delivery)
    if not valid:
        delivery.error = "invalid signature or stale timestamp"
        raise WebhookError("Invalid webhook signature")
    try:
        event = json.loads(body)
    except json.JSONDecodeError as e:
        delivery.error = f"bad JSON: {e}"
        raise WebhookError("Invalid JSON body") from e
    delivery.event_type = event.get("type", "")
    delivery.payload = event
    try:
        result = apply_event(session, ctx, company, event)
        delivery.processed = True
        return result
    except WebhookError as e:
        delivery.error = str(e)
        raise


def apply_event(session: Session, ctx, company: Company, event: dict) -> dict:
    etype = event.get("type")
    if etype == "document.status":
        return _apply_status(session, ctx, company, event)
    if etype == "supplier_invoice":
        return _apply_supplier_invoice(session, ctx, company, event)
    if etype == "alert":
        audit.record(session, company_id=company.id, action="alert", actor="orchida",
                     detail={"message": event.get("message", ""), "message_en": event.get("message_en", "")})
        return {"ok": True, "type": "alert"}
    raise WebhookError(f"Unknown event type '{etype}'")


def _apply_status(session: Session, ctx, company: Company, event: dict) -> dict:
    sub = event.get("submission_uuid")
    doc = session.scalar(
        select(Document).where(Document.company_id == company.id, Document.submission_uuid == sub)
    )
    if doc is None:
        raise WebhookError(f"No document for submission {sub}")
    status = event.get("status")
    target = {"synced": DocState.SYNCED, "accepted": DocState.ACCEPTED, "rejected": DocState.REJECTED}.get(status)
    if target is None:
        raise WebhookError(f"Unknown status '{status}'")
    if doc.state == target.value:
        return {"ok": True, "document_id": doc.id, "duplicate": True}  # idempotent
    try:
        frm, to = transition(doc, target)
    except InvalidTransition:
        # Late/duplicate callback after finalisation — record but do not corrupt state.
        audit.record(session, company_id=company.id, document_id=doc.id, actor="orchida",
                     action="webhook_ignored", detail={"status": status, "current": doc.state})
        return {"ok": True, "document_id": doc.id, "ignored": True}
    if status == "rejected":
        doc.rejection_code = event.get("code")
        doc.rejection_reason = event.get("reason") or event.get("reason_en")
        doc.last_error = doc.rejection_reason
    if event.get("authority_ref"):
        doc.authority_ref = event["authority_ref"]
    audit.record(session, company_id=company.id, document_id=doc.id, actor="orchida",
                 action="webhook_status", from_state=frm, to_state=to,
                 detail={"status": status, "code": event.get("code"), "reason": event.get("reason"),
                         "authority_ref": event.get("authority_ref")})
    ctx.odoo.update_move_state(company, doc.odoo_id, to, doc.submission_uuid, doc.last_error)
    if status == "rejected":
        from . import notifications

        notifications.notify_rejection(session, ctx, company, doc)
    if status in ("accepted", "rejected"):
        from .orchestrator import check_batch_completion

        check_batch_completion(session, ctx, doc)
    return {"ok": True, "document_id": doc.id, "state": to}


def _apply_supplier_invoice(session: Session, ctx, company: Company, event: dict) -> dict:
    from .orchestrator import create_inbound

    payload = event.get("payload") or {}
    doc = create_inbound(session, ctx, company, payload, actor="orchida")
    return {"ok": True, "document_id": doc.id, "state": doc.state}


def deliver_local(ctx, company_id: int, event: dict) -> dict:
    """Simulator entry point: build a signed delivery and run the SAME
    verification + application path as the public HTTP endpoint.

    Inside a pipeline run it reuses the shared session (inline/test mode);
    from timer threads it opens its own session and commits.
    """
    from .context import current_session

    shared = current_session.get()
    if shared is not None:
        return _deliver(ctx, shared, company_id, event, commit=False)
    with ctx.sessions() as session:
        token = current_session.set(session)
        try:
            return _deliver(ctx, session, company_id, event, commit=True)
        finally:
            current_session.reset(token)


def _deliver(ctx, session: Session, company_id: int, event: dict, commit: bool) -> dict:
    company = session.get(Company, company_id)
    if company is None:
        raise WebhookError(f"Unknown company {company_id}")
    body = json.dumps(event, ensure_ascii=False).encode()
    ts = str(int(time.time()))
    secret = decrypt_text(company.webhook_secret) if company.webhook_secret else ""
    sig = webhook_signature(secret, ts, body)
    try:
        result = process_delivery(session, ctx, company, body, sig, ts)
        if commit:
            session.commit()
        return result
    except WebhookError:
        if commit:
            session.commit()  # keep the delivery log
        raise
