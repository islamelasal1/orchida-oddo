"""Pipeline orchestrator — the asynchronous heart of the connector.

Outbound (sales): posted -> queued -> [worker] preparing (normalize, map,
validate) -> signed (ECDSA + encrypted archive) -> submitted (Orchida OAuth2 /
mTLS) -> webhook: synced -> accepted / rejected.
Inbound (purchases): received -> [worker] preparing (reverse mapping) ->
draft vendor bill created in Odoo -> bill_created.

Failures: validation issues -> dead letter (never submitted); transient
transport errors -> exponential-backoff retries; exhausted -> dead letter;
authority rejection -> dead letter with the exact reason. Selective resend
reuses the same document (no duplicates, no ledger impact).
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from . import adapters, audit, mapping, notifications, validation
from .models import Archive, Batch, Company, Document, Job, MockOdooMove, PartnerProfile, utcnow
from .queue import enqueue
from .retry import PermanentError, TransientError, next_run_at
from .security import encrypt_text, key_fingerprint, sign_payload
from .state import DLQ_STATES, FINAL_STATES, DocState, transition

log = logging.getLogger("orchida.pipeline")


@dataclass
class Context:
    settings: object
    sessions: sessionmaker
    orchida: object  # OrchidaTransport
    odoo: object  # OdooClient
    broker: object = None  # message broker (DB default / Redis)


# --- Normalization ---------------------------------------------------------


def normalize(company: Company, payload: dict) -> tuple[dict, dict]:
    """Odoo account.move-shaped payload -> canonical invoice + demo meta."""
    move_type = payload.get("move_type", "out_invoice")
    doc_type = {"out_invoice": "invoice", "out_refund": "credit_note", "in_invoice": "supplier_invoice"}.get(
        payload.get("doc_type", move_type), payload.get("doc_type", "invoice")
    )
    lines = []
    for l in payload.get("lines", []):
        lines.append(
            {
                "name": l.get("name", ""),
                "product_code": l.get("product_code", ""),
                "internal_code": l.get("internal_code", ""),
                "uom": l.get("uom", "Units"),
                "quantity": float(l.get("quantity", 0)),
                "unit_price": float(l.get("unit_price", 0)),
                "discount_pct": float(l.get("discount_pct", 0)),
                "tax": l.get("tax", "standard_vat"),
                "tax_rate": l.get("tax_rate"),
                "unsupported_odoo_tax": l.get("unsupported_odoo_tax", False),
                "odoo_tax_category_missing": l.get("odoo_tax_category_missing", False),
            }
        )
    # Document-level fees/charges (spec figure 1: الخصومات، الرسوم، طريقة الدفع).
    # Fees become tagged lines so validation, tax breakdown, UBL/JSON adapters,
    # PDF and tax reports all carry them without special-casing downstream.
    for fee in payload.get("fees") or []:
        lines.append({
            "name": fee.get("name", "رسوم"),
            "product_code": fee.get("product_code", ""),
            "internal_code": "",
            "uom": fee.get("uom", "Units"),
            "quantity": 1.0,
            "unit_price": float(fee.get("amount", 0)),
            "discount_pct": 0.0,
            "tax": fee.get("tax", "standard_vat"),
            "tax_rate": fee.get("tax_rate"),
            "is_fee": True,
        })
    net = round(sum(l["quantity"] * l["unit_price"] * (1 - l["discount_pct"] / 100) for l in lines), 2)
    tax = round(
        sum(
            l["quantity"] * l["unit_price"] * (1 - l["discount_pct"] / 100)
            * mapping.line_rate(company.country_code, l) / 100
            for l in lines
        ),
        2,
    )
    partner = payload.get("partner", {}) or {}
    canonical = {
        "name": payload.get("name", ""),
        "doc_type": doc_type,
        "issue_date": payload.get("invoice_date") or payload.get("issue_date") or date.today().isoformat(),
        "due_date": payload.get("due_date", ""),
        "currency": payload.get("currency", company.currency),
        "payment_method": payload.get("payment_method", "credit"),
        "purchase_order": payload.get("purchase_order", ""),
        # ZATCA chain inputs — managed per EGS unit by the Orchida ZATCA module
        # (ICV counter, PIH chain, signed QR); carried through when supplied.
        "uuid": payload.get("uuid", ""),
        "issue_time": payload.get("issue_time", ""),
        "icv": payload.get("icv"),
        "pih": payload.get("pih", ""),
        "transaction_code": payload.get("transaction_code", ""),
        "qr_tlv": payload.get("qr_tlv", ""),
        # Credit/debit note linkage (BR-KSA-56) + issuance reason (KSA-10).
        "original_invoice": payload.get("original_invoice", ""),
        "original_uuid": payload.get("original_uuid", ""),
        "reason": payload.get("reason", ""),
        # Supply/delivery data (OM 15-day issue window; ETA delivery weights).
        "delivery_date": payload.get("delivery_date", ""),
        "gross_weight": payload.get("gross_weight"),
        "net_weight": payload.get("net_weight"),
        # ETA foreign-currency invoices require the EGP exchange rate.
        "currency_exchange_rate": payload.get("currency_exchange_rate"),
        "partner": {
            "odoo_id": partner.get("odoo_id"),
            "name": partner.get("name", ""),
            "vat": (partner.get("vat") or "").strip(),
            "type": partner.get("type", "business"),
            "country": partner.get("country", company.country_code),
            "address": partner.get("address", ""),
            # Structured national address (ZATCA buyer address / ETA receiver).
            "street": partner.get("street", ""),
            "building_number": partner.get("building_number", ""),
            "district": partner.get("district", ""),
            "city": partner.get("city", ""),
            "region": partner.get("region", ""),
            "postal_code": partner.get("postal_code", ""),
        },
        "lines": lines,
        # Odoo sends authoritative totals; recompute when absent.
        "amount_untaxed": float(payload["amount_untaxed"]) if "amount_untaxed" in payload else net,
        "amount_tax": float(payload["amount_tax"]) if "amount_tax" in payload else tax,
        "amount_total": float(payload["amount_total"]) if "amount_total" in payload else round(net + tax, 2),
    }
    meta = {"simulate": payload.get("simulate", "ok")}
    return canonical, meta


def attach_mapped_codes(session: Session, company: Company, canonical: dict) -> dict:
    mapped = {"uom": {}, "tax": {}, "payment": ""}
    for l in canonical["lines"]:
        for kind, key in (("uom", l["uom"]), ("tax", l["tax"])):
            if key not in mapped[kind]:
                code = mapping.resolve(session, company.id, kind, key)
                if code:
                    mapped[kind][key] = code
    mapped["payment"] = mapping.resolve(session, company.id, "payment", canonical["payment_method"]) or ""
    canonical["_mapped"] = mapped
    return canonical


def upsert_partner(session: Session, company: Company, partner: dict) -> PartnerProfile:
    profile = None
    if partner.get("odoo_id") is not None:
        profile = session.scalar(
            select(PartnerProfile).where(
                PartnerProfile.company_id == company.id, PartnerProfile.odoo_partner_id == partner["odoo_id"]
            )
        )
    if profile is None:
        profile = PartnerProfile(company_id=company.id, odoo_partner_id=partner.get("odoo_id"), name=partner.get("name", ""))
        session.add(profile)
    profile.name = partner.get("name", profile.name)
    profile.tax_id = partner.get("vat", "") or profile.tax_id
    profile.country_code = partner.get("country", company.country_code)
    profile.buyer_type = partner.get("type", "business")
    profile.address = partner.get("address", "") or profile.address
    profile.issues = [] if profile.tax_id else [{"code": "missing_tax_id", "message": "الرقم الضريبي غير مسجل"}]
    session.flush()
    return profile


# --- Entry points ----------------------------------------------------------


def create_outbound(session: Session, ctx: Context, company: Company, payload: dict, actor: str = "odoo",
                    batch_id: str | None = None) -> Document:
    # Idempotency: one connector document per Odoo move. Re-posting the same
    # move (addon retry / network replay) never duplicates records — in-flight
    # or accepted docs are returned as-is; rejected/DLQ docs are selectively
    # resent on the same record.
    odoo_id = payload.get("odoo_id")
    if odoo_id is not None:
        existing = session.scalar(
            select(Document)
            .where(Document.company_id == company.id, Document.odoo_id == odoo_id, Document.direction == "outbound")
            .order_by(Document.created_at.desc())
            .limit(1)
        )
        if existing is not None:
            if existing.state in {s.value for s in DLQ_STATES}:
                selective_resend(session, ctx, existing, actor=f"{actor}:replay")
                existing._orchida_duplicate = True  # type: ignore[attr-defined]
            else:
                audit.record(session, company_id=company.id, document_id=existing.id, actor=actor,
                             action="duplicate_ignored", detail={"odoo_id": odoo_id, "state": existing.state})
                existing._orchida_duplicate = True  # type: ignore[attr-defined]
            return existing
    canonical, _meta = normalize(company, payload)
    # Partner tax profiles (spec figure 3): a VAT customized once on the profile
    # backfills future documents that arrive without it — fix once, pass forever.
    profile = upsert_partner(session, company, canonical["partner"])
    if not canonical["partner"].get("vat") and profile.tax_id:
        canonical["partner"]["vat"] = profile.tax_id
        payload.setdefault("partner", {})["vat"] = profile.tax_id
    doc = Document(
        id=str(uuid.uuid4()),
        company_id=company.id,
        batch_id=batch_id,
        direction="outbound",
        doc_type=canonical["doc_type"],
        odoo_id=payload.get("odoo_id"),
        name=canonical["name"],
        partner_name=canonical["partner"]["name"],
        partner_tax_id=canonical["partner"]["vat"],
        currency=canonical["currency"],
        amount_untaxed=canonical["amount_untaxed"],
        amount_tax=canonical["amount_tax"],
        amount_total=canonical["amount_total"],
        issue_date=canonical["issue_date"],
        state=DocState.POSTED.value,
        payload=payload,
    )
    session.add(doc)
    session.flush()
    audit.record(session, company_id=company.id, document_id=doc.id, actor=actor, action="document_received",
                 to_state=DocState.POSTED.value, detail={"name": doc.name, "odoo_id": doc.odoo_id, "total": doc.amount_total})
    frm, to = transition(doc, DocState.QUEUED)
    enqueue(session, doc.id, "outbound_submit", max_attempts=ctx.settings.retry_max_attempts, broker=ctx.broker)
    audit.record(session, company_id=company.id, document_id=doc.id, actor="system", action="state_change", from_state=frm, to_state=to)
    from .odoo_client import RoutingOdooClient, SimulatedOdoo

    sim_odoo = isinstance(ctx.odoo, SimulatedOdoo) or (isinstance(ctx.odoo, RoutingOdooClient) and ctx.odoo.demo)
    if sim_odoo and doc.odoo_id is not None:
        session.add(MockOdooMove(
            company_id=company.id, odoo_id=doc.odoo_id,
            move_type="out_refund" if doc.doc_type == "credit_note" else "out_invoice",
            name=doc.name, partner=doc.partner_name, amount_total=doc.amount_total,
            currency=doc.currency, state="posted", orchida_state="queued",
        ))
    return doc


def create_batch(session: Session, ctx: Context, company: Company, payloads: list[dict], label: str = "",
                 actor: str = "odoo") -> Batch:
    """Bulk submission (roadmap: batch processing for month-end pressure).

    All documents are enqueued atomically in one transaction; workers drain
    them concurrently. Completion is detected as documents finalize and fires
    a multi-channel notification.
    """
    batch = Batch(id=str(uuid.uuid4()), company_id=company.id, label=label or f"Batch {utcnow():%Y-%m-%d %H:%M}")
    session.add(batch)
    session.flush()
    for payload in payloads:
        create_outbound(session, ctx, company, payload, actor=actor, batch_id=batch.id)
    audit.record(session, company_id=company.id, actor=actor, action="batch_created",
                 detail={"batch_id": batch.id, "label": batch.label, "count": len(payloads)})
    return batch


def check_batch_completion(session: Session, ctx: Context, doc: Document) -> None:
    """Called whenever a document reaches a final state."""
    if not doc.batch_id:
        return
    batch = session.get(Batch, doc.batch_id)
    if batch is None or batch.completed_at is not None:
        return
    siblings = session.scalars(select(Document).where(Document.batch_id == batch.id)).all()
    final_values = {s.value for s in FINAL_STATES}
    if any(d.state not in final_values for d in siblings):
        return
    batch.completed_at = utcnow()
    stats = {
        "total": len(siblings),
        "accepted": sum(1 for d in siblings if d.state == DocState.ACCEPTED.value),
        "failed": sum(1 for d in siblings if d.state in (DocState.REJECTED.value, DocState.DEAD_LETTER.value)),
    }
    company = session.get(Company, batch.company_id)
    audit.record(session, company_id=batch.company_id, actor="system", action="batch_completed",
                 detail={"batch_id": batch.id, **stats})
    notifications.notify_batch_completed(session, ctx, company, batch, stats)


def create_inbound(session: Session, ctx: Context, company: Company, payload: dict, actor: str = "orchida") -> Document:
    doc = Document(
        id=str(uuid.uuid4()),
        company_id=company.id,
        direction="inbound",
        doc_type="supplier_invoice",
        name=payload.get("name", "SUP-INV"),
        partner_name=(payload.get("partner") or {}).get("name", ""),
        partner_tax_id=(payload.get("partner") or {}).get("vat", ""),
        currency=payload.get("currency", company.currency),
        amount_untaxed=float(payload.get("amount_untaxed", 0)),
        amount_tax=float(payload.get("amount_tax", 0)),
        amount_total=float(payload.get("amount_total", 0)),
        issue_date=payload.get("issue_date", date.today().isoformat()),
        state=DocState.RECEIVED.value,
        payload=payload,
    )
    session.add(doc)
    session.flush()
    audit.record(session, company_id=company.id, document_id=doc.id, actor=actor, action="supplier_invoice_received",
                 to_state=DocState.RECEIVED.value, detail={"name": doc.name, "supplier": doc.partner_name})
    enqueue(session, doc.id, "inbound_bill", max_attempts=ctx.settings.retry_max_attempts, broker=ctx.broker)
    return doc


def selective_resend(session: Session, ctx: Context, doc: Document, actor: str, corrections: dict | None = None,
                     refreshed_payload: dict | None = None) -> Document:
    """Accountant fixes a rejected/dead document and resubmits — same record.

    Odoo can refresh the invoice snapshot after a tax configuration change;
    identity checks prevent accidentally replacing a different invoice.
    """
    if doc.state not in {s.value for s in DLQ_STATES}:
        raise ValueError(f"Document {doc.id} is not in the dead-letter queue (state={doc.state})")
    # Inbound bills need an inbound-specific retry path; do not enqueue them as
    # outbound invoices or report a successful resend that never processes.
    if doc.direction != "outbound":
        raise ValueError("Inbound supplier bill resend is not supported")
    if refreshed_payload is not None:
        if not isinstance(refreshed_payload, dict) or doc.direction != "outbound" or doc.odoo_id is None:
            raise ValueError("Refreshed payload requires an outbound Odoo invoice")
        if refreshed_payload.get("odoo_id") != doc.odoo_id or refreshed_payload.get("name") != doc.name:
            raise ValueError("Refreshed payload does not match the original Odoo invoice")
        original = doc.payload or {}
        if refreshed_payload.get("move_type") != original.get("move_type"):
            raise ValueError("Refreshed payload cannot change the Odoo document type")
        payload = dict(refreshed_payload)
    else:
        payload = dict(doc.payload or {})
    corrections = corrections or {}
    if "partner_vat" in corrections:
        payload.setdefault("partner", {})
        payload["partner"] = {**payload["partner"], "vat": corrections["partner_vat"]}
    if "payment_method" in corrections:
        payload["payment_method"] = corrections["payment_method"]
    if "lines" in corrections:  # [{index, uom?, tax?}]
        lines = list(payload.get("lines", []))
        for fix in corrections["lines"]:
            i = int(fix.get("index", -1))
            if 0 <= i < len(lines):
                lines[i] = {**lines[i], **{k: v for k, v in fix.items() if k in ("uom", "tax", "quantity", "unit_price")}}
        payload["lines"] = lines
        for k in ("amount_untaxed", "amount_tax", "amount_total"):
            payload.pop(k, None)  # recompute after line edits
    payload.pop("simulate", None)  # a corrected resend goes through the clean path
    canonical, _ = normalize(session.get(Company, doc.company_id), payload)
    if canonical["doc_type"] != doc.doc_type:
        raise ValueError("Resend cannot change the document type")
    doc.payload = payload
    doc.partner_tax_id = canonical["partner"]["vat"]
    doc.amount_untaxed, doc.amount_tax, doc.amount_total = canonical["amount_untaxed"], canonical["amount_tax"], canonical["amount_total"]
    if refreshed_payload is not None:
        doc.partner_name = canonical["partner"]["name"]
        doc.partner_tax_id = canonical["partner"]["vat"]
        doc.currency = canonical["currency"]
        doc.issue_date = canonical["issue_date"]
    doc.attempts = 0
    doc.rejection_code = None
    doc.rejection_reason = None
    doc.last_error = None
    doc.submission_uuid = None
    frm, to = transition(doc, DocState.QUEUED)
    enqueue(session, doc.id, "outbound_submit", max_attempts=ctx.settings.retry_max_attempts, broker=ctx.broker)
    audit.record(session, company_id=doc.company_id, document_id=doc.id, actor=actor, action="selective_resend",
                 from_state=frm, to_state=to,
                 detail={"corrections": corrections, "odoo_payload_refreshed": refreshed_payload is not None})
    return doc


# --- Worker handlers ---------------------------------------------------------


def process_job(session: Session, job: Job, worker_name: str, ctx: Context) -> None:
    from .context import current_session

    token = current_session.set(session)
    try:
        doc = session.get(Document, job.document_id)
        if doc is None:
            job.state = "dead"
            job.last_error = "document missing"
            return
        company = session.get(Company, doc.company_id)
        if job.kind == "outbound_submit":
            _process_outbound(session, job, doc, company, worker_name, ctx)
        elif job.kind == "inbound_bill":
            _process_inbound(session, job, doc, company, worker_name, ctx)
        else:
            job.state = "dead"
            job.last_error = f"unknown job kind {job.kind}"
    finally:
        current_session.reset(token)


def _move(session, ctx, company, doc, to, actor, action="state_change", detail=None):
    frm, to = transition(doc, to)
    audit.record(session, company_id=company.id, document_id=doc.id, actor=actor, action=action,
                 from_state=frm, to_state=to, detail=detail)
    ctx.odoo.update_move_state(company, doc.odoo_id, to, doc.submission_uuid, doc.last_error)
    if to in {s.value for s in FINAL_STATES}:
        check_batch_completion(session, ctx, doc)


def _dead(session, ctx, company, doc, job, reason, actor, detail=None):
    doc.last_error = reason
    _move(session, ctx, company, doc, DocState.DEAD_LETTER, actor, action="dead_letter", detail=detail)
    job.state = "dead"
    job.last_error = reason
    notifications.notify_dead_letter(session, ctx, company, doc)


def _process_outbound(session: Session, job: Job, doc: Document, company: Company, worker: str, ctx: Context) -> None:
    if doc.state not in (DocState.QUEUED.value, DocState.RETRYING.value):
        job.state = "done"  # idempotent: already handled (e.g. resend raced)
        return
    _move(session, ctx, company, doc, DocState.PREPARING, worker)

    canonical, meta = normalize(company, doc.payload or {})
    issues = validation.validate_invoice(session, company, canonical)
    if issues:
        reason = " | ".join(i.message for i in issues)
        _dead(session, ctx, company, doc, job, reason, worker,
              detail={"issues": [i.as_dict() for i in issues]})
        audit.record(session, company_id=company.id, document_id=doc.id, actor=worker, action="validation_failed",
                     detail={"issues": [i.as_dict() for i in issues]})
        return

    canonical = attach_mapped_codes(session, company, canonical)
    adapter = adapters.get(company.adapter_key)
    envelope = adapter.transform(canonical, company)

    # Digital signature + encrypted legal archive
    signature = sign_payload(company.signing_key_encrypted, envelope.encode())
    session.add(Archive(
        document_id=doc.id, format=adapter.format, content_encrypted=encrypt_text(envelope),
        signature_b64=signature, signer_fingerprint=key_fingerprint(company.public_key_pem),
        # Legal minimum per jurisdiction (e.g. Morocco/Oman 10y) overrides the default.
        retention_years=mapping.retention_years(company.country_code, ctx.settings.archive_retention_years),
    ))
    _move(session, ctx, company, doc, DocState.SIGNED, worker, action="signed",
          detail={"format": adapter.format, "authority": adapter.authority, "fingerprint": key_fingerprint(company.public_key_pem)})

    # Submit to Orchida (OAuth2 / mTLS in production)
    try:
        result = ctx.orchida.submit(company, envelope, adapter.format,
                                    meta={**meta, "attempt": job.attempts + 1, "document_id": doc.id, "name": doc.name})
    except TransientError as e:
        job.attempts += 1
        doc.attempts = job.attempts
        doc.last_error = str(e)
        if job.attempts >= job.max_attempts:
            _dead(session, ctx, company, doc, job, f"استنفدت المحاولات ({job.attempts}): {e}", worker,
                  detail={"attempts": job.attempts})
        else:
            run_at = next_run_at(job.attempts, ctx.settings.retry_base_seconds, ctx.settings.retry_cap_seconds)
            _move(session, ctx, company, doc, DocState.RETRYING, worker, action="retry_scheduled",
                  detail={"attempt": job.attempts, "next_run_at": run_at.isoformat(), "error": str(e)})
            job.state = "pending"
            job.run_at = run_at
            job.last_error = str(e)
        return
    except PermanentError as e:
        _dead(session, ctx, company, doc, job, str(e), worker)
        return

    doc.submission_uuid = result.submission_uuid
    doc.last_error = None
    _move(session, ctx, company, doc, DocState.SUBMITTED, worker, action="submitted",
          detail={"submission_uuid": result.submission_uuid, "adapter": adapter.key})
    job.state = "done"
    # Inline simulator mode: deliver the status callbacks now that the
    # submission uuid is visible in this session.
    drain = getattr(ctx.orchida, "drain_inline", None)
    if drain:
        session.flush()
        drain()


def _process_inbound(session: Session, job: Job, doc: Document, company: Company, worker: str, ctx: Context) -> None:
    if doc.state not in (DocState.RECEIVED.value, DocState.RETRYING.value):
        job.state = "done"
        return
    _move(session, ctx, company, doc, DocState.PREPARING, worker)
    payload = doc.payload or {}
    try:
        lines = []
        for l in payload.get("lines", []):
            uom = mapping.reverse_resolve(session, company.id, "uom", l.get("uom_code", "EA")) or "Units"
            tax = mapping.reverse_resolve(session, company.id, "tax", l.get("tax_code", "")) or "standard_vat"
            lines.append({
                "name": l.get("name", ""),
                "quantity": float(l.get("quantity", 1)),
                "unit_price": float(l.get("unit_price", 0)),
                "discount_pct": float(l.get("discount_pct", 0)),
                "uom": uom,
                "tax": tax,
            })
        if not lines:
            raise PermanentError("فاتورة مورد بدون بنود — لا يمكن إنشاء مسودة")
        bill = {
            "name": doc.name,
            "ref": doc.name,
            "issue_date": doc.issue_date,
            "currency": doc.currency,
            "partner": payload.get("partner", {"name": doc.partner_name, "vat": doc.partner_tax_id}),
            "lines": lines,
            "amount_total": doc.amount_total,
        }
        odoo_id = ctx.odoo.create_draft_vendor_bill(company, bill)
        doc.odoo_id = odoo_id
        _move(session, ctx, company, doc, DocState.BILL_CREATED, worker, action="vendor_bill_created",
              detail={"odoo_id": odoo_id, "lines": len(lines)})
        job.state = "done"
    except PermanentError as e:
        _dead(session, ctx, company, doc, job, str(e), worker)
    except Exception as e:  # noqa: BLE001 — treat as transient (Odoo unreachable etc.)
        job.attempts += 1
        doc.attempts = job.attempts
        doc.last_error = str(e)
        if job.attempts >= job.max_attempts:
            _dead(session, ctx, company, doc, job, f"استنفدت المحاولات: {e}", worker)
        else:
            _move(session, ctx, company, doc, DocState.RETRYING, worker, action="retry_scheduled",
                  detail={"attempt": job.attempts, "error": str(e)})
            job.state = "pending"
            job.run_at = next_run_at(job.attempts, ctx.settings.retry_base_seconds, ctx.settings.retry_cap_seconds)
            job.last_error = str(e)
