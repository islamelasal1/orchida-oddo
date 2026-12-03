"""Per-execution session context.

Within one pipeline run (worker job or webhook delivery) every participant —
orchestrator, simulated Odoo client, inline simulator callbacks — shares the
same SQLAlchemy session/transaction. This avoids SQLite write-lock contention
and makes inline (test) mode deterministic. Outside a run (timer threads,
HTTP requests) each participant opens its own session.
"""
from __future__ import annotations

from contextvars import ContextVar

from sqlalchemy.orm import Session

current_session: ContextVar[Session | None] = ContextVar("orchida_session", default=None)
