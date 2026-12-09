"""Document lifecycle state machine (mirrors the spec's pipeline diagram).

Outbound: posted -> queued -> preparing -> signed -> submitted -> synced
          -> accepted | rejected
Transient failures: -> retrying -> preparing ; exhausted -> dead_letter
Validation failures: preparing -> dead_letter (never leaves the connector)
Inbound: received -> preparing -> bill_created | dead_letter
Selective resend: rejected/dead_letter -> queued (same document, no duplicates)
"""
from __future__ import annotations

from enum import Enum

from .models import Document, utcnow


class DocState(str, Enum):
    POSTED = "posted"
    QUEUED = "queued"
    PREPARING = "preparing"
    SIGNED = "signed"
    SUBMITTED = "submitted"
    SYNCED = "synced"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    RETRYING = "retrying"
    DEAD_LETTER = "dead_letter"
    RECEIVED = "received"
    BILL_CREATED = "bill_created"


FINAL_STATES = {DocState.ACCEPTED, DocState.REJECTED, DocState.DEAD_LETTER, DocState.BILL_CREATED}
DLQ_STATES = {DocState.REJECTED, DocState.DEAD_LETTER}

TRANSITIONS: dict[str, set[str]] = {
    DocState.POSTED: {DocState.QUEUED},
    DocState.QUEUED: {DocState.PREPARING, DocState.DEAD_LETTER},
    DocState.PREPARING: {DocState.SIGNED, DocState.DEAD_LETTER, DocState.BILL_CREATED, DocState.RETRYING},
    DocState.SIGNED: {DocState.SUBMITTED, DocState.RETRYING, DocState.DEAD_LETTER},
    DocState.SUBMITTED: {DocState.SYNCED, DocState.ACCEPTED, DocState.REJECTED, DocState.RETRYING, DocState.DEAD_LETTER},
    DocState.SYNCED: {DocState.ACCEPTED, DocState.REJECTED},
    DocState.RETRYING: {DocState.PREPARING, DocState.DEAD_LETTER},
    DocState.REJECTED: {DocState.QUEUED},  # selective resend
    DocState.DEAD_LETTER: {DocState.QUEUED},  # selective resend
    DocState.ACCEPTED: set(),
    DocState.RECEIVED: {DocState.PREPARING, DocState.DEAD_LETTER},
    DocState.BILL_CREATED: set(),
}


class InvalidTransition(Exception):
    def __init__(self, frm: str, to: str):
        super().__init__(f"Illegal state transition {frm} -> {to}")
        self.frm, self.to = frm, to


def transition(doc: Document, to: str | DocState) -> tuple[str, str]:
    """Validate + apply a transition; returns (from, to). Caller audits/commits."""
    to = DocState(to).value
    frm = doc.state
    if to not in TRANSITIONS.get(frm, set()):
        raise InvalidTransition(frm, to)
    doc.state = to
    doc.updated_at = utcnow()
    if to == DocState.SUBMITTED:
        doc.submitted_at = utcnow()
    if to in {s.value for s in FINAL_STATES}:
        doc.finalized_at = utcnow()
    return frm, to
