"""Retry policy — exponential backoff with jitter for transient failures."""
from __future__ import annotations

import random
from datetime import timedelta

from .models import utcnow


class TransientError(Exception):
    """Network / 5xx / timeout — worth retrying."""


class PermanentError(Exception):
    """4xx / business rejection — do not retry blindly."""


def backoff_delay(attempt: int, base: float = 2.0, cap: float = 300.0) -> float:
    """attempt is 1-based. delay = base * 2^(attempt-1) + jitter, capped."""
    raw = base * (2 ** max(0, attempt - 1))
    jitter = random.uniform(0, base / 2)
    return min(cap, raw + jitter)


def next_run_at(attempt: int, base: float = 2.0, cap: float = 300.0):
    return utcnow() + timedelta(seconds=backoff_delay(attempt, base, cap))
