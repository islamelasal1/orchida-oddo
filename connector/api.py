"""REST API — integration endpoints (Odoo addon / Orchida) + dashboard API."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import adapters, app_settings, audit, egypt, mapping, notifications, orchestrator, reports, setup_templates, tax_engines, webhooks
from .models import (
    ApiKey, Archive, AuditEvent, Batch, Company, Document, Job, MappingRule, MockOdooMove, Notification,
    OutboxMessage, PartnerProfile, utcnow,
)
from .security import (
    Principal, decrypt_text, generate_api_key, generate_signing_keypair, hash_key, key_fingerprint, verify_signature,
)
from .state import DLQ_STATES, DocState

import time as _time
_STARTED_AT = _time.time()

router = APIRouter(prefix="/api/v1")


# --- Dependencies -----------------------------------------------------------


def get_ctx(request: Request):
    return request.app.state.ctx


def get_session(request: Request):
    with request.app.state.sessions() as session:
        yield session


def get_principal(request: Request, session: Session = Depends(get_session)) -> Principal:
    auth = request.headers.get("authorization", "")
    key = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key", "")
    if not key:
        raise HTTPException(401, "Missing API key")
    row = session.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(key), ApiKey.revoked_at.is_(None)))
    if row is None:
        raise HTTPException(401, "Invalid or revoked API key")
    row.last_used_at = utcnow()
    session.commit()
    return Principal(key_id=row.id, role=row.role, company_id=row.company_id, label=row.label)


def require(role: str):
    def dep(p: Principal = Depends(get_principal)) -> Principal:
        if not p.can(role):
            raise HTTPException(403, f"Requires role '{role}'")
        return p
    return dep


def scoped_company(p: Principal, session: Session, company_id: int | None) -> int | None:
    """Enforce multi-company isolation for non-admin keys."""
    if p.company_id is not None:
        if company_id is not None and company_id != p.company_id:
            raise HTTPException(403, "Key is scoped to another company")
        return p.company_id
    return company_id


def _doc_dict(d: Document, payload: bool = False) -> dict:
    out = {
        "id": d.id, "company_id": d.company_id, "batch_id": d.batch_id, "direction": d.direction, "doc_type": d.doc_type,
        "odoo_id": d.odoo_id, "name": d.name, "partner_name": d.partner_name, "partner_tax_id": d.partner_tax_id,
        "currency": d.currency, "amount_untaxed": d.amount_untaxed, "amount_tax": d.amount_tax,
        "amount_total": d.amount_total, "issue_date": d.issue_date, "state": d.state,
        "submission_uuid": d.submission_uuid, "authority_ref": d.authority_ref,
        "rejection_code": d.rejection_code, "rejection_reason": d.rejection_reason,
        "attempts": d.attempts, "last_error": d.last_error,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "submitted_at": d.submitted_at.isoformat() if d.submitted_at else None,
        "finalized_at": d.finalized_at.isoformat() if d.finalized_at else None,
    }
    if payload:
        out["payload"] = d.payload
    return out


def _event_dict(e: AuditEvent) -> dict:
    return {
        "id": e.id, "company_id": e.company_id, "document_id": e.document_id, "actor": e.actor,
        "action": e.action, "from_state": e.from_state, "to_state": e.to_state, "detail": e.detail,
        "created_at": e.created_at.isoformat() if e.created_at else None,
    }


def _get_doc(session: Session, p: Principal, doc_id: str) -> Document:
    doc = session.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    if p.company_id is not None and doc.company_id != p.company_id:
        raise HTTPException(403, "Document belongs to another company")
    return doc


# --- Integration: documents ---------------------------------------------------


@router.post("/documents", status_code=202)
def post_document(body: dict, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("integration"))):
    """Called by the Odoo addon the moment an invoice/credit note is posted."""
    ctx = get_ctx(request)
    company_id = p.company_id
    if company_id is None:
        code = body.get("company_code")
        company = session.scalar(select(Company).where(Company.code == code)) if code else None
        if company is None:
            raise HTTPException(400, "Admin keys must pass company_code")
        company_id = company.id
    company = session.get(Company, company_id)
    if not body.get("name") or not body.get("lines"):
        raise HTTPException(422, "name and lines are required")
    doc = orchestrator.create_outbound(session, ctx, company, body, actor=f"odoo:{p.label}")
    duplicate = getattr(doc, "_orchida_duplicate", False)
    session.commit()
    payload = {"document_id": doc.id, "state": doc.state, "odoo_id": doc.odoo_id, "duplicate": duplicate}
    return JSONResponse(status_code=200 if duplicate else 202, content=payload)


@router.get("/documents")
def list_documents(
    request: Request, company_id: int | None = None, state: str | None = None, direction: str | None = None,
    q: str | None = None, batch_id: str | None = None, limit: int = 100, offset: int = 0,
    session: Session = Depends(get_session), p: Principal = Depends(require("viewer")),
):
    company_id = scoped_company(p, session, company_id)
    stmt = select(Document).order_by(Document.created_at.desc(), Document.id.desc())
    if company_id is not None:
        stmt = stmt.where(Document.company_id == company_id)
    if state:
        stmt = stmt.where(Document.state == state)
    if direction:
        stmt = stmt.where(Document.direction == direction)
    if batch_id:
        stmt = stmt.where(Document.batch_id == batch_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Document.name.ilike(like) | Document.partner_name.ilike(like))
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.scalars(stmt.limit(min(limit, 500)).offset(offset)).all()
    return {"total": total, "items": [_doc_dict(d) for d in rows]}


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    doc = _get_doc(session, p, doc_id)
    events = session.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_id).order_by(AuditEvent.id)).all()
    archive = session.scalar(select(Archive).where(Archive.document_id == doc_id).order_by(Archive.id.desc()))
    company = session.get(Company, doc.company_id)
    return {
        **_doc_dict(doc, payload=True),
        "company": {"id": company.id, "name": company.name, "code": company.code, "country": company.country_code,
                    "adapter": company.adapter_key, "authority": adapters.get(company.adapter_key).authority},
        "events": [_event_dict(e) for e in events],
        "archive": {
            "format": archive.format, "signature_b64": archive.signature_b64[:48] + "…",
            "signer_fingerprint": archive.signer_fingerprint, "signed_at": archive.signed_at.isoformat(),
            "retention_years": archive.retention_years,
        } if archive else None,
    }


@router.post("/documents/{doc_id}/resend")
def resend_document(doc_id: str, body: dict | None = None, request: Request = None,
                    session: Session = Depends(get_session), p: Principal = Depends(require("accountant"))):
    """Selective resend — fix & resubmit without duplicating records."""
    ctx = get_ctx(request)
    doc = _get_doc(session, p, doc_id)
    try:
        orchestrator.selective_resend(session, ctx, doc, actor=f"{p.role}:{p.label}",
                                     corrections=(body or {}).get("corrections"),
                                     refreshed_payload=(body or {}).get("refreshed_payload"))
    except ValueError as e:
        raise HTTPException(409, str(e))
    session.commit()
    return {"document_id": doc.id, "state": doc.state}


@router.get("/dead-letter")
def dead_letter(request: Request, company_id: int | None = None, session: Session = Depends(get_session),
                p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(Document).where(Document.state.in_([s.value for s in DLQ_STATES])).order_by(Document.updated_at.desc())
    if company_id is not None:
        stmt = stmt.where(Document.company_id == company_id)
    rows = session.scalars(stmt.limit(200)).all()
    return {"items": [_doc_dict(d) for d in rows]}


@router.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: str, request: Request, session: Session = Depends(get_session),
                 p: Principal = Depends(require("viewer"))):
    """Printable bilingual PDF copy of the e-invoice (with QR + signature info)."""
    from .pdf import render_invoice_pdf

    doc = _get_doc(session, p, doc_id)
    company = session.get(Company, doc.company_id)
    try:
        content = render_invoice_pdf(session, company, doc)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in doc.name)
    return Response(content=content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="invoice_{safe}.pdf"'})


@router.get("/archives/{doc_id}")
def get_archive(doc_id: str, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("accountant"))):
    doc = _get_doc(session, p, doc_id)
    archive = session.scalar(select(Archive).where(Archive.document_id == doc_id).order_by(Archive.id.desc()))
    if archive is None:
        raise HTTPException(404, "No archive for this document")
    company = session.get(Company, doc.company_id)
    content = decrypt_text(archive.content_encrypted)
    valid = verify_signature(company.public_key_pem, content.encode(), archive.signature_b64)
    return {"document_id": doc_id, "format": archive.format, "content": content,
            "signature_valid": valid, "signer_fingerprint": archive.signer_fingerprint,
            "signed_at": archive.signed_at.isoformat(), "retention_years": archive.retention_years}


# --- Webhooks (public, HMAC-verified) ------------------------------------------


@router.post("/webhooks/orchida")
async def orchida_webhook(
    request: Request,
    x_orchida_company: str = Header(default=""),
    x_orchida_timestamp: str = Header(default=""),
    x_orchida_signature: str = Header(default=""),
    session: Session = Depends(get_session),
):
    ctx = get_ctx(request)
    company = session.scalar(select(Company).where(Company.code == x_orchida_company))
    if company is None:
        raise HTTPException(401, "Unknown company")
    # Bound memory use before parsing or logging an untrusted payload.
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 1024 * 1024:
            raise HTTPException(413, "Webhook body exceeds 1 MiB")
        chunks.append(chunk)
    body = b"".join(chunks)
    try:
        result = webhooks.process_delivery(session, ctx, company, body, x_orchida_signature, x_orchida_timestamp)
    except webhooks.WebhookError as e:
        session.commit()
        raise HTTPException(e.status_code, str(e))
    session.commit()
    return result


# --- Dashboard: stats / events / audit -------------------------------------------


@router.get("/stats")
def stats(request: Request, company_id: int | None = None, session: Session = Depends(get_session),
          p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    base = select(Document.state, func.count(Document.id)).group_by(Document.state)
    if company_id is not None:
        base = base.where(Document.company_id == company_id)
    by_state = {s: n for s, n in session.execute(base).all()}
    midnight = datetime.combine(date.today(), datetime.min.time())
    today_stmt = select(func.count(Document.id)).where(Document.created_at >= midnight)
    if company_id is not None:
        today_stmt = today_stmt.where(Document.company_id == company_id)
    today = session.scalar(today_stmt) or 0
    q_stmt = select(func.count(Job.id)).where(Job.state.in_(["pending", "running"]))
    queue_depth = session.scalar(q_stmt) or 0
    accepted = by_state.get("accepted", 0)
    rejected = by_state.get("rejected", 0) + by_state.get("dead_letter", 0)
    finalized = accepted + rejected
    # Average submission->finalisation latency over recent accepted docs
    recent = session.scalars(
        select(Document).where(Document.state == "accepted", Document.submitted_at.is_not(None), Document.finalized_at.is_not(None))
        .order_by(Document.finalized_at.desc()).limit(100)
    ).all()
    latencies = [(d.finalized_at - d.submitted_at).total_seconds() for d in recent]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None
    total_amount_stmt = select(func.coalesce(func.sum(Document.amount_total), 0)).where(Document.direction == "outbound")
    if company_id is not None:
        total_amount_stmt = total_amount_stmt.where(Document.company_id == company_id)
    return {
        "by_state": by_state, "today": today, "queue_depth": queue_depth,
        "acceptance_rate": round(accepted / finalized * 100, 1) if finalized else None,
        "avg_finalize_seconds": avg_latency,
        "dlq_count": rejected,
        "in_processing": sum(by_state.get(s, 0) for s in ("queued", "preparing", "signed", "submitted", "synced", "retrying", "posted")),
        "total_outbound_amount": session.scalar(total_amount_stmt) or 0,
    }


@router.get("/events")
def events(request: Request, company_id: int | None = None, limit: int = 40,
           session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(min(limit, 200))
    if company_id is not None:
        stmt = stmt.where(AuditEvent.company_id == company_id)
    return {"items": [_event_dict(e) for e in session.scalars(stmt).all()]}


@router.get("/audit")
def audit_trail(request: Request, company_id: int | None = None, document_id: str | None = None,
                limit: int = 200, offset: int = 0, session: Session = Depends(get_session),
                p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc())
    if company_id is not None:
        stmt = stmt.where(AuditEvent.company_id == company_id)
    if document_id:
        stmt = stmt.where(AuditEvent.document_id == document_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.scalars(stmt.limit(min(limit, 500)).offset(offset)).all()
    return {"total": total, "items": [_event_dict(e) for e in rows]}


# --- Companies / keys / connections ------------------------------------------------


def _company_dict(c: Company, session: Session) -> dict:
    ad = adapters.get(c.adapter_key)
    keys = session.scalars(select(ApiKey).where(ApiKey.company_id == c.id, ApiKey.revoked_at.is_(None))).all()
    days = (c.cert_expires_at - date.today()).days if c.cert_expires_at else None
    return {
        "id": c.id, "code": c.code, "name": c.name, "legal_name": c.legal_name, "country": c.country_code,
        "tax_registration_number": c.tax_registration_number, "currency": c.currency, "branch": c.branch,
        "activity_code": c.activity_code,
        "adapter": {"key": ad.key, "authority": ad.authority, "name_ar": ad.name_ar, "name_en": ad.name_en, "format": ad.format},
        "cert_expires_at": c.cert_expires_at.isoformat() if c.cert_expires_at else None,
        "cert_days_left": days,
        "signer_fingerprint": key_fingerprint(c.public_key_pem) if c.public_key_pem else None,
        "keys": [{"id": k.id, "label": k.label, "role": k.role, "prefix": k.prefix, "created_at": k.created_at.isoformat()} for k in keys],
        "odoo_connected": bool(c.odoo_url), "transport": "sim" if not c.odoo_url else "jsonrpc",
        "alert_email": c.alert_email, "alert_phone": c.alert_phone,
        "notification_channels": c.notification_channels or ["in_app", "email", "sms"],
    }


@router.get("/companies")
def list_companies(request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    stmt = select(Company).order_by(Company.id)
    if p.company_id is not None:
        stmt = stmt.where(Company.id == p.company_id)
    return {"items": [_company_dict(c, session) for c in session.scalars(stmt).all()]}


@router.post("/companies", status_code=201)
def create_company(body: dict, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("admin"))):
    from .demo import provision_company

    required = ("code", "name", "country_code", "tax_registration_number")
    if any(not body.get(k) for k in required):
        raise HTTPException(422, f"Required: {required}")
    if session.scalar(select(Company).where(Company.code == body["code"])):
        raise HTTPException(409, "Company code already exists")
    company, integration_key = provision_company(session, body)
    audit.record(session, company_id=company.id, actor=f"admin:{p.label}", action="company_created", detail={"code": company.code})
    session.commit()
    return {**_company_dict(company, session), "integration_key": integration_key}


@router.post("/companies/{company_id}/rotate-key")
def rotate_key(company_id: int, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("admin"))):
    company = session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    old = session.scalars(select(ApiKey).where(ApiKey.company_id == company_id, ApiKey.role == "integration", ApiKey.revoked_at.is_(None))).all()
    for k in old:
        k.revoked_at = utcnow()
    new_key = generate_api_key()
    session.add(ApiKey(company_id=company_id, role="integration", label=f"{company.code} integration", key_hash=hash_key(new_key), prefix=new_key[:12]))
    audit.record(session, company_id=company_id, actor=f"admin:{p.label}", action="api_key_rotated", detail={"revoked": [k.id for k in old]})
    session.commit()
    return {"integration_key": new_key, "prefix": new_key[:12]}


@router.get("/adapters")
def list_adapters(p: Principal = Depends(require("viewer"))):
    return {"items": [
        {"key": a.key, "country": a.country, "authority": a.authority, "name_ar": a.name_ar,
         "name_en": a.name_en, "format": a.format, "currency": a.currency, "extra_rules": a.extra_rules}
        for a in adapters.all_adapters()
    ]}


# --- Mappings / partners -------------------------------------------------------------


@router.get("/mappings/{company_id}")
def get_mappings(company_id: int, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    if company_id is None:
        raise HTTPException(400, "company_id required")
    return mapping.dump(session, company_id)


@router.put("/mappings/{company_id}")
def put_mappings(company_id: int, body: dict, request: Request, session: Session = Depends(get_session),
                 p: Principal = Depends(require("accountant"))):
    company_id = scoped_company(p, session, company_id)
    if company_id is None or session.get(Company, company_id) is None:
        raise HTTPException(400, "Valid company_id required")
    kind = body.get("kind")
    if kind not in ("uom", "tax", "payment"):
        raise HTTPException(422, "kind must be uom/tax/payment")
    rules = body.get("rules", [])
    changed = []
    for r in rules:
        source = (r.get("source") or "").strip()
        if not source:
            continue
        row = session.scalar(select(MappingRule).where(MappingRule.company_id == company_id, MappingRule.kind == kind, MappingRule.source == source))
        if row is None:
            row = MappingRule(company_id=company_id, kind=kind, source=source)
            session.add(row)
        row.target = (r.get("target") or "").strip()
        row.label = r.get("label", "")
        row.active = bool(r.get("active", True))
        changed.append(source)
    audit.record(session, company_id=company_id, actor=f"{p.role}:{p.label}", action="mapping_updated",
                 detail={"kind": kind, "sources": changed})
    session.commit()
    return mapping.dump(session, company_id)


@router.get("/partners/{company_id}")
def get_partners(company_id: int, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    rows = session.scalars(select(PartnerProfile).where(PartnerProfile.company_id == company_id).order_by(PartnerProfile.name)).all()
    return {"items": [
        {"id": r.id, "odoo_partner_id": r.odoo_partner_id, "name": r.name, "tax_id": r.tax_id,
         "country": r.country_code, "buyer_type": r.buyer_type, "address": r.address, "issues": r.issues or []}
        for r in rows
    ]}


@router.put("/partners/{company_id}/{partner_id}")
def update_partner(company_id: int, partner_id: int, body: dict, request: Request,
                   session: Session = Depends(get_session), p: Principal = Depends(require("accountant"))):
    """Customize a customer/supplier tax profile (spec figure 3)."""
    company_id = scoped_company(p, session, company_id)
    profile = session.get(PartnerProfile, partner_id)
    if profile is None or (company_id is not None and profile.company_id != company_id):
        raise HTTPException(404, "Partner profile not found")
    changed = {}
    for k in ("name", "tax_id", "buyer_type", "address", "email", "country_code"):
        if k in body:
            setattr(profile, k, body[k])
            changed[k] = body[k]
    if "buyer_type" in changed and changed["buyer_type"] not in ("business", "person", "foreign"):
        raise HTTPException(422, "buyer_type must be business/person/foreign")
    profile.issues = [] if profile.tax_id else [{"code": "missing_tax_id", "message": "الرقم الضريبي غير مسجل"}]
    audit.record(session, company_id=profile.company_id, actor=f"{p.role}:{p.label}", action="partner_updated",
                 detail={"partner_id": profile.id, **changed})
    session.commit()
    return {"id": profile.id, "tax_id": profile.tax_id, "issues": profile.issues}


@router.post("/partners/{company_id}/{partner_id}/fix-resend")
def partner_fix_resend(company_id: int, partner_id: int, request: Request,
                       session: Session = Depends(get_session), p: Principal = Depends(require("accountant"))):
    """Fix the partner's tax ID and selectively resend outbound DLQ documents.

    Inbound bills require a separate retry path and are intentionally excluded.
    """
    ctx = get_ctx(request)
    company_id = scoped_company(p, session, company_id)
    profile = session.get(PartnerProfile, partner_id)
    if profile is None or (company_id is not None and profile.company_id != company_id):
        raise HTTPException(404, "Partner profile not found")
    if not profile.tax_id:
        raise HTTPException(422, "Set the partner tax_id first (PUT the profile)")
    dlq = session.scalars(
        select(Document).where(Document.company_id == profile.company_id,
                               Document.direction == "outbound",
                               Document.state.in_([s.value for s in DLQ_STATES]))
    ).all()
    resent = []
    for d in dlq:
        partner = (d.payload or {}).get("partner", {})
        matches = (profile.odoo_partner_id is not None and partner.get("odoo_id") == profile.odoo_partner_id) \
            or (partner.get("name") == profile.name)
        if matches:
            orchestrator.selective_resend(session, ctx, d, actor=f"{p.role}:{p.label}",
                                          corrections={"partner_vat": profile.tax_id})
            resent.append(d.id)
    profile.issues = []
    audit.record(session, company_id=profile.company_id, actor=f"{p.role}:{p.label}", action="partner_fix_resend",
                 detail={"partner_id": profile.id, "resent": resent})
    session.commit()
    return {"resent": len(resent), "document_ids": resent}


# --- Simulated Odoo view (demo) ---------------------------------------------------------


@router.get("/odoo/moves")
def odoo_moves(request: Request, company_id: int | None = None, session: Session = Depends(get_session),
               p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(MockOdooMove).order_by(MockOdooMove.id.desc()).limit(200)
    if company_id is not None:
        stmt = stmt.where(MockOdooMove.company_id == company_id)
    return {"items": [
        {"odoo_id": m.odoo_id, "company_id": m.company_id, "move_type": m.move_type, "name": m.name,
         "partner": m.partner, "amount_total": m.amount_total, "currency": m.currency, "state": m.state,
         "orchida_state": m.orchida_state, "submission_uuid": m.submission_uuid,
         "created_at": m.created_at.isoformat()}
        for m in session.scalars(stmt).all()
    ]}


# --- Batches (roadmap: batch processing) ------------------------------------------------------


@router.post("/documents/batch", status_code=202)
def post_batch(body: dict, request: Request, session: Session = Depends(get_session),
               p: Principal = Depends(require("integration"))):
    """Bulk submission — e.g. month-end closing. Enqueued atomically, drained by workers."""
    ctx = get_ctx(request)
    items = body.get("items") or []
    if not items or len(items) > 500:
        raise HTTPException(422, "items must contain 1..500 documents")
    company_id = p.company_id
    if company_id is None:
        code = body.get("company_code")
        company = session.scalar(select(Company).where(Company.code == code)) if code else None
        if company is None:
            raise HTTPException(400, "Admin keys must pass company_code")
        company_id = company.id
    company = session.get(Company, company_id)
    for it in items:
        if not it.get("name") or not it.get("lines"):
            raise HTTPException(422, "each item needs name and lines")
    batch = orchestrator.create_batch(session, ctx, company, items, label=body.get("label", ""), actor=f"odoo:{p.label}")
    session.commit()
    docs = session.scalars(select(Document).where(Document.batch_id == batch.id).order_by(Document.created_at)).all()
    return {"batch_id": batch.id, "count": len(items), "state": "queued",
            "documents": [{"odoo_id": d.odoo_id, "document_id": d.id, "name": d.name, "state": d.state} for d in docs]}


def _batch_dict(b: Batch, session: Session) -> dict:
    rows = session.execute(
        select(Document.state, func.count(Document.id)).where(Document.batch_id == b.id).group_by(Document.state)
    ).all()
    by_state = {s: n for s, n in rows}
    total = sum(by_state.values())
    done = sum(n for s, n in by_state.items() if s in ("accepted", "rejected", "dead_letter", "bill_created"))
    return {
        "id": b.id, "company_id": b.company_id, "label": b.label, "total": total, "done": done,
        "progress": round(done / total * 100, 1) if total else 0,
        "by_state": by_state, "completed_at": b.completed_at.isoformat() if b.completed_at else None,
        "created_at": b.created_at.isoformat(),
    }


@router.get("/batches")
def list_batches(company_id: int | None = None, session: Session = Depends(get_session),
                 p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(Batch).order_by(Batch.created_at.desc()).limit(100)
    if company_id is not None:
        stmt = stmt.where(Batch.company_id == company_id)
    return {"items": [_batch_dict(b, session) for b in session.scalars(stmt).all()]}


@router.get("/batches/{batch_id}")
def get_batch(batch_id: str, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    b = session.get(Batch, batch_id)
    if b is None:
        raise HTTPException(404, "Batch not found")
    if p.company_id is not None and b.company_id != p.company_id:
        raise HTTPException(403, "Batch belongs to another company")
    docs = session.scalars(select(Document).where(Document.batch_id == batch_id).order_by(Document.created_at)).all()
    return {**_batch_dict(b, session), "documents": [_doc_dict(d) for d in docs]}


# --- Tax reports (roadmap: exportable reports) ---------------------------------------------------


@router.get("/reports/tax")
def tax_report(company_id: int | None = None, date_from: str | None = None, date_to: str | None = None,
               direction: str = "outbound", format: str = "json", all_states: bool = False,
               request: Request = None, session: Session = Depends(get_session),
               p: Principal = Depends(require("accountant"))):
    ctx = get_ctx(request)
    company_id = scoped_company(p, session, company_id)
    if company_id is None:
        raise HTTPException(400, "company_id required")
    company = session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    today = date.today()
    date_from = date_from or today.replace(day=1).isoformat()
    date_to = date_to or today.isoformat()
    report = reports.generate(session, ctx, company, date_from, date_to, direction=direction, include_all_states=all_states)
    audit.record(session, company_id=company_id, actor=f"{p.role}:{p.label}", action="report_generated",
                 detail={"from": date_from, "to": date_to, "format": format, "rows": len(report["rows"])})
    session.commit()
    if format == "csv":
        fname = f"tax_report_{company.code}_{date_from}_{date_to}.csv"
        return Response(content=reports.to_csv(report), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{fname}"'})
    return report


# --- Live tax engine (roadmap) ---------------------------------------------------------------------


@router.post("/tax/calculate")
def tax_calculate(body: dict, request: Request, session: Session = Depends(get_session),
                  p: Principal = Depends(require("viewer"))):
    ctx = get_ctx(request)
    company_id = scoped_company(p, session, body.get("company_id"))
    if company_id is None:
        code = body.get("company_code")
        company = session.scalar(select(Company).where(Company.code == code)) if code else None
        company_id = company.id if company else None
    if company_id is None:
        raise HTTPException(400, "company_id or company_code required")
    company = session.get(Company, company_id)
    canonical, _ = orchestrator.normalize(company, body)
    return tax_engines.compute(ctx, company, canonical)


# --- Setup wizard (roadmap: per-country templates) ---------------------------------------------------


@router.get("/setup/templates")
def setup_templates_list(p: Principal = Depends(require("viewer"))):
    return {"items": setup_templates.template_list()}


@router.get("/setup/eg-business")
def setup_eg_business(p: Principal = Depends(require("viewer"))):
    """Egypt business catalog: ISIC activity codes + business profiles."""
    return egypt.catalog()


# --- App settings (default country — Egypt) ----------------------------------


@router.get("/settings/app")
def get_app_settings(request: Request, session: Session = Depends(get_session),
                     p: Principal = Depends(require("viewer"))):
    ctx = get_ctx(request)
    country = app_settings.get_default_country(session, ctx.settings)
    return {
        "default_country": country,
        "supported_countries": app_settings.supported_countries(),
        "default_company_id": app_settings.default_company_id(session, ctx.settings),
    }


@router.put("/settings/app")
def put_app_settings(body: dict, request: Request, session: Session = Depends(get_session),
                     p: Principal = Depends(require("admin"))):
    country = body.get("default_country")
    if not country:
        raise HTTPException(422, "default_country is required")
    try:
        country = app_settings.set_default_country(session, country)
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit.record(session, company_id=None, actor=f"admin:{p.label}", action="default_country_changed",
                 detail={"default_country": country})
    session.commit()
    ctx = get_ctx(request)
    return {"default_country": country, "default_company_id": app_settings.default_company_id(session, ctx.settings)}


@router.post("/setup/company", status_code=201)
def setup_company(body: dict, request: Request, session: Session = Depends(get_session),
                  p: Principal = Depends(require("admin"))):
    from .demo import provision_company

    country = body.get("country")
    try:
        spec = setup_templates.company_spec_from_template(country, body)
    except KeyError as e:
        raise HTTPException(422, str(e))
    if not body.get("code") or not body.get("name") or not body.get("tax_registration_number"):
        raise HTTPException(422, "code, name and tax_registration_number are required")
    if session.scalar(select(Company).where(Company.code == body["code"])):
        raise HTTPException(409, "Company code already exists")
    company, integration_key = provision_company(session, spec)
    audit.record(session, company_id=company.id, actor=f"admin:{p.label}", action="company_created",
                 detail={"code": company.code, "template": country})
    session.commit()
    return {
        **_company_dict(company, session),
        "integration_key": integration_key,
        "webhook_secret": decrypt_text(company.webhook_secret),
        "template": setup_templates.TEMPLATES[country],
        "next_steps": [
            "Install odoo_addon/orchida_connector in Odoo 17",
            "Settings → Accounting → Orchida Connector: paste URL, API key, company code, webhook secret",
            "Post an invoice — it flows automatically",
        ],
    }


# --- Flexible validation rules (roadmap) ---------------------------------------------------------------


@router.get("/validation/rules")
def validation_rules(p: Principal = Depends(require("viewer"))):
    from .validation import RULE_CATALOG

    return {"items": RULE_CATALOG}


@router.get("/companies/{company_id}/validation")
def get_validation(company_id: int, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    company = session.get(Company, company_id) if company_id else None
    if company is None:
        raise HTTPException(400, "Valid company_id required")
    return {"company_id": company_id, "overrides": company.validation_overrides or {}}


@router.put("/companies/{company_id}/validation")
def put_validation(company_id: int, body: dict, request: Request, session: Session = Depends(get_session),
                   p: Principal = Depends(require("admin"))):
    company = session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    overrides = body.get("overrides")
    if not isinstance(overrides, dict):
        raise HTTPException(422, "overrides must be an object")
    allowed = {"require_buyer_tax_for_business", "buyer_tax_threshold", "totals_tolerance", "max_future_days",
               "seller_tax_pattern", "disabled_rules", "per_type"}
    bad = set(overrides) - allowed
    if bad:
        raise HTTPException(422, f"Unknown override keys: {sorted(bad)}")
    company.validation_overrides = overrides
    audit.record(session, company_id=company_id, actor=f"admin:{p.label}", action="validation_rules_updated",
                 detail={"overrides": overrides})
    session.commit()
    return {"company_id": company_id, "overrides": overrides}


# --- Company settings (notification channels etc.) -------------------------------------------------------


@router.put("/companies/{company_id}")
def update_company(company_id: int, body: dict, request: Request, session: Session = Depends(get_session),
                   p: Principal = Depends(require("admin"))):
    company = session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    editable = {"name", "legal_name", "alert_email", "alert_phone"}
    changed = {}
    for k in editable:
        if k in body:
            setattr(company, k, body[k])
            changed[k] = body[k]
    if "notification_channels" in body:
        channels = body["notification_channels"]
        if not isinstance(channels, list) or any(c not in ("in_app", "email", "sms") for c in channels):
            raise HTTPException(422, "notification_channels must be a list of in_app/email/sms")
        company.notification_channels = channels
        changed["notification_channels"] = channels
    audit.record(session, company_id=company_id, actor=f"admin:{p.label}", action="company_updated", detail=changed)
    session.commit()
    return _company_dict(company, session)


# --- Notifications (roadmap: multi-channel) ------------------------------------------------------------------


def _notif_dict(n: Notification) -> dict:
    return {"id": n.id, "company_id": n.company_id, "document_id": n.document_id, "event_type": n.event_type,
            "severity": n.severity, "title": n.title, "title_en": n.title_en, "body": n.body, "body_en": n.body_en,
            "channels": n.channels or [], "read": n.read, "created_at": n.created_at.isoformat()}


@router.get("/notifications")
def list_notifications(company_id: int | None = None, unread_only: bool = False, limit: int = 60,
                       session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(Notification).order_by(Notification.id.desc()).limit(min(limit, 200))
    if company_id is not None:
        stmt = stmt.where(Notification.company_id == company_id)
    if unread_only:
        stmt = stmt.where(Notification.read.is_(False))
    items = session.scalars(stmt).all()
    unread_stmt = select(func.count(Notification.id)).where(Notification.read.is_(False))
    if company_id is not None:
        unread_stmt = unread_stmt.where(Notification.company_id == company_id)
    return {"items": [_notif_dict(n) for n in items], "unread": session.scalar(unread_stmt) or 0}


@router.post("/notifications/{notif_id}/read")
def read_notification(notif_id: int, session: Session = Depends(get_session), p: Principal = Depends(require("viewer"))):
    n = session.get(Notification, notif_id)
    if n is None:
        raise HTTPException(404, "Notification not found")
    if p.company_id is not None and n.company_id != p.company_id:
        raise HTTPException(403, "Notification belongs to another company")
    n.read = True
    session.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def read_all_notifications(company_id: int | None = None, session: Session = Depends(get_session),
                           p: Principal = Depends(require("viewer"))):
    company_id = scoped_company(p, session, company_id)
    stmt = select(Notification).where(Notification.read.is_(False))
    if company_id is not None:
        stmt = stmt.where(Notification.company_id == company_id)
    for n in session.scalars(stmt).all():
        n.read = True
    session.commit()
    return {"ok": True}


@router.get("/outbox")
def outbox(company_id: int | None = None, limit: int = 60, session: Session = Depends(get_session),
           p: Principal = Depends(require("admin"))):
    stmt = select(OutboxMessage).order_by(OutboxMessage.id.desc()).limit(min(limit, 200))
    if company_id is not None:
        stmt = stmt.where(OutboxMessage.company_id == company_id)
    return {"items": [
        {"id": m.id, "company_id": m.company_id, "channel": m.channel, "recipient": m.recipient,
         "subject": m.subject, "body": m.body, "status": m.status, "provider_response": m.provider_response,
         "created_at": m.created_at.isoformat()}
        for m in session.scalars(stmt).all()
    ]}


# --- Demo controls ------------------------------------------------------------------------


@router.post("/demo/generate")
def demo_generate(body: dict, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("admin"))):
    from .demo import generate_invoice

    ctx = get_ctx(request)
    if not ctx.settings.demo_mode:
        raise HTTPException(400, "Demo mode disabled")
    company_id = body.get("company_id")
    company = session.get(Company, company_id) if company_id else session.scalar(select(Company).order_by(Company.id))
    if company is None:
        raise HTTPException(404, "No company")
    scenario = body.get("scenario", "ok")
    doc = generate_invoice(session, ctx, company, scenario=scenario)
    session.commit()
    return {"document_id": doc.id, "state": doc.state, "scenario": scenario, "company_id": company.id}


@router.post("/demo/inbound")
def demo_inbound(body: dict, request: Request, session: Session = Depends(get_session), p: Principal = Depends(require("admin"))):
    from .demo import generate_inbound

    ctx = get_ctx(request)
    if not ctx.settings.demo_mode:
        raise HTTPException(400, "Demo mode disabled")
    company_id = body.get("company_id")
    company = session.get(Company, company_id) if company_id else session.scalar(select(Company).order_by(Company.id))
    if company is None:
        raise HTTPException(404, "No company")
    generate_inbound(ctx, company)
    return {"ok": True, "company_id": company.id}


@router.post("/demo/batch")
def demo_batch(body: dict, request: Request, session: Session = Depends(get_session),
               p: Principal = Depends(require("admin"))):
    from .demo import generate_batch

    ctx = get_ctx(request)
    if not ctx.settings.demo_mode:
        raise HTTPException(400, "Demo mode disabled")
    company_id = body.get("company_id")
    company = session.get(Company, company_id) if company_id else session.scalar(select(Company).order_by(Company.id))
    if company is None:
        raise HTTPException(404, "No company")
    size = max(1, min(int(body.get("size", 10)), 50))
    batch = generate_batch(session, ctx, company, size=size)
    session.commit()
    return {"batch_id": batch.id, "count": size, "company_id": company.id}


@router.post("/demo/autopilot")
def demo_autopilot(body: dict, request: Request, p: Principal = Depends(require("admin"))):
    request.app.state.autopilot_enabled = bool(body.get("enabled", True))
    return {"autopilot": request.app.state.autopilot_enabled}


@router.get("/demo/state")
def demo_state(request: Request, p: Principal = Depends(require("viewer"))):
    st = request.app.state
    return {
        "demo_mode": st.ctx.settings.demo_mode,
        "autopilot": getattr(st, "autopilot_enabled", False),
        "admin_token_hint": st.ctx.settings.admin_token if st.ctx.settings.demo_mode else None,
        "demo_keys": getattr(st, "demo_keys", {}),
        "workers": st.ctx.settings.worker_count,
        "transport": st.ctx.settings.transport,
    }


@router.get("/me")
def me(p: Principal = Depends(get_principal)):
    return {"role": p.role, "company_id": p.company_id, "label": p.label}


@router.get("/metrics")
def metrics(session: Session = Depends(get_session)):
    """Prometheus-format operational metrics (scrape endpoint, read-only)."""
    lines = ["# HELP orchida_documents_total Documents by state", "# TYPE orchida_documents_total gauge"]
    for state, n in session.execute(select(Document.state, func.count(Document.id)).group_by(Document.state)).all():
        lines.append(f'orchida_documents_total{{state="{state}"}} {n}')
    queue_depth = session.scalar(select(func.count(Job.id)).where(Job.state.in_(["pending", "running"]))) or 0
    dlq = session.scalar(select(func.count(Document.id)).where(Document.state.in_([s.value for s in DLQ_STATES]))) or 0
    unread = session.scalar(select(func.count(Notification.id)).where(Notification.read.is_(False))) or 0
    outbox_failed = session.scalar(select(func.count(OutboxMessage.id)).where(OutboxMessage.status == "failed")) or 0
    lines += [
        "# HELP orchida_queue_depth Pending/running jobs", "# TYPE orchida_queue_depth gauge",
        f"orchida_queue_depth {queue_depth}",
        "# HELP orchida_dlq_total Rejected/dead-letter documents", "# TYPE orchida_dlq_total gauge",
        f"orchida_dlq_total {dlq}",
        "# HELP orchida_notifications_unread Unread in-app notifications", "# TYPE orchida_notifications_unread gauge",
        f"orchida_notifications_unread {unread}",
        "# HELP orchida_outbox_failed Failed email/SMS deliveries", "# TYPE orchida_outbox_failed gauge",
        f"orchida_outbox_failed {outbox_failed}",
        "# HELP orchida_uptime_seconds Process uptime", "# TYPE orchida_uptime_seconds gauge",
        f"orchida_uptime_seconds {round(_time.time() - _STARTED_AT, 1)}",
    ]
    return Response(content="\n".join(lines) + "\n", media_type="text/plain; version=0.0.4; charset=utf-8")
