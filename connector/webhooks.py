"""Webhook ingestion — Orchida pushes status updates; no polling.

Every delivery is HMAC-SHA256 verified with the company's shared secret and a
timestamp freshness window. Supplier events are deduplicated per company;
status transitions are idempotent, but alert replays are not deduplicated.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit
from .models import Company, Document, SupplierWebhookReceipt, WebhookDelivery
from .security import decrypt_text, verify_webhook_signature, webhook_signature
from .state import DocState, InvalidTransition, transition

log = logging.getLogger("orchida.webhooks")


class WebhookError(Exception):
    status_code = 400


class WebhookAuthError(WebhookError):
    status_code = 401


class WebhookConflict(WebhookError):
    status_code = 409


def _reject_json_constant(value: str):
    raise ValueError(f"Invalid JSON constant: {value}")


def process_delivery(session: Session, ctx, company: Company, body: bytes, signature: str, timestamp: str) -> dict:
    """Verify + log + apply one webhook delivery. Caller commits."""
    from .context import current_session

    token = current_session.set(session)
    try:
        secret = decrypt_text(company.webhook_secret) if company.webhook_secret else ""
        valid = verify_webhook_signature(secret, timestamp, body, signature, ctx.settings.webhook_max_skew_seconds)
        delivery = WebhookDelivery(company_id=company.id, signature_valid=valid)
        session.add(delivery)
        if not valid:
            delivery.error = "invalid signature or stale timestamp"
            raise WebhookAuthError("Invalid webhook signature")
        try:
            event = json.loads(body, parse_constant=_reject_json_constant)
        except (ValueError, UnicodeDecodeError) as e:
            delivery.error = "bad JSON"
            raise WebhookError("Invalid JSON body") from e
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            delivery.error = "invalid event structure"
            raise WebhookError("Event must be an object with a string type")
        delivery.event_type = event["type"][:40]
        delivery.payload = event
        try:
            result = apply_event(session, ctx, company, event)
            delivery.processed = True
            return result
        except WebhookError as e:
            delivery.error = str(e)
            raise
    finally:
        current_session.reset(token)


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
    if not isinstance(sub, str) or not sub.strip() or len(sub) > 64:
        raise WebhookError("A non-empty submission_uuid is required")
    doc = session.scalar(
        select(Document).where(Document.company_id == company.id, Document.submission_uuid == sub)
    )
    if doc is None:
        raise WebhookError(f"No document for submission {sub}")
    status = event.get("status")
    if not isinstance(status, str):
        raise WebhookError("A valid status is required")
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

    payload = event.get("payload")
    if not isinstance(payload, dict):
        raise WebhookError("supplier_invoice payload must be an object")
    if not isinstance(payload.get("name"), str) or not payload["name"].strip() or len(payload["name"]) > 80:
        raise WebhookError("supplier_invoice requires an invoice name of at most 80 characters")
    if not isinstance(payload.get("partner"), dict) or not isinstance(payload.get("lines"), list):
        raise WebhookError("supplier_invoice requires a partner object and lines array")
    partner = payload["partner"]
    for field, limit in (("name", 200), ("vat", 40)):
        value = partner.get(field, "")
        if not isinstance(value, str) or len(value) > limit:
            raise WebhookError(f"supplier_invoice partner.{field} must be a string of at most {limit} characters")
    if "currency" in payload and (not isinstance(payload["currency"], str) or not 3 <= len(payload["currency"]) <= 8):
        raise WebhookError("supplier_invoice currency must be a string of 3 to 8 characters")
    if "issue_date" in payload:
        from datetime import date
        try:
            if not isinstance(payload["issue_date"], str) or date.fromisoformat(payload["issue_date"]).isoformat() != payload["issue_date"]:
                raise ValueError()
        except ValueError:
            raise WebhookError("supplier_invoice issue_date must be YYYY-MM-DD") from None
    if any(not isinstance(line, dict) for line in payload["lines"]):
        raise WebhookError("supplier_invoice lines must be objects")
    for line in payload["lines"]:
        for field in ("name", "uom_code", "tax_code"):
            if field in line and not isinstance(line[field], str):
                raise WebhookError(f"supplier_invoice line {field} must be a string")
        for field in ("quantity", "unit_price", "discount_pct"):
            if field in line:
                try:
                    value = float(line[field])
                    if isinstance(line[field], bool) or not math.isfinite(value):
                        raise ValueError()
                except (TypeError, ValueError, OverflowError):
                    raise WebhookError(f"supplier_invoice line {field} must be finite") from None
    for field in ("amount_untaxed", "amount_tax", "amount_total"):
        if field in payload:
            try:
                value = float(payload[field])
                if isinstance(payload[field], bool) or not math.isfinite(value):
                    raise ValueError()
            except (TypeError, ValueError, OverflowError):
                raise WebhookError(f"supplier_invoice {field} must be finite") from None
    event_id = event.get("event_id")
    if event_id is not None and (not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 256):
        raise WebhookError("event_id must be a non-empty string of at most 256 characters")
    # Hash canonical JSON, not wire bytes: whitespace/key ordering or a newly
    # signed timestamp must not create a second bill. Explicit supplier event
    # IDs are preferred; a payload hash preserves compatibility with senders
    # that do not yet have event IDs. Never log sensitive invoice contents.
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    payload_hash = hashlib.sha256(encoded).hexdigest()
    event_key = ("id:" + hashlib.sha256(event_id.encode()).hexdigest()) if event_id is not None else ("payload:" + payload_hash)
    # An atomic insert, in the same transaction as the document and job,
    # handles concurrent redeliveries. A SQLite SAVEPOINT alone is unsafe in
    # legacy transaction mode because releasing it can commit independently.
    dialect = session.get_bind().dialect.name
    if dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    elif dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        raise RuntimeError(f"Supplier webhook deduplication is unsupported for {dialect}")
    stmt = insert(SupplierWebhookReceipt).values(
        company_id=company.id, event_key=event_key, payload_hash=payload_hash
    ).on_conflict_do_nothing(index_elements=["company_id", "event_key"])
    inserted = session.execute(stmt).rowcount == 1
    receipt = session.scalar(select(SupplierWebhookReceipt).where(
        SupplierWebhookReceipt.company_id == company.id, SupplierWebhookReceipt.event_key == event_key))
    if not inserted:
        if receipt is None:
            raise WebhookConflict("Supplier event is not yet available; retry later")
        if receipt.payload_hash != payload_hash:
            raise WebhookConflict("Supplier event_id was reused with different content")
        doc = session.get(Document, receipt.document_id) if receipt.document_id else None
        if doc is None:
            raise WebhookConflict("Supplier event is not yet available; retry later")
        return {"ok": True, "document_id": doc.id, "state": doc.state, "duplicate": True}
    doc = create_inbound(session, ctx, company, payload, actor="orchida")
    receipt.document_id = doc.id
    session.flush()
    return {"ok": True, "document_id": doc.id, "state": doc.state, "duplicate": False}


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
