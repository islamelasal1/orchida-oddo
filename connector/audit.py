"""Audit trail — every update, who performed it, from/to states."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .models import AuditEvent


def record(
    session: Session,
    *,
    company_id: int | None,
    action: str,
    actor: str,
    document_id: str | None = None,
    from_state: str | None = None,
    to_state: str | None = None,
    detail: dict[str, Any] | None = None,
) -> AuditEvent:
    ev = AuditEvent(
        company_id=company_id,
        document_id=document_id,
        actor=actor,
        action=action,
        from_state=from_state,
        to_state=to_state,
        detail=detail,
    )
    session.add(ev)
    return ev
