"""Orchida platform transport.

Production: OAuth2 client-credentials + optional mTLS, HTTP submission API.
Demo: an in-process simulator of the Orchida platform + tax authority that
issues tokens, accepts submissions, and pushes HMAC-signed status webhooks
(synced / accepted / rejected) back to the connector — exactly the contract the
real platform uses. Failure injection drives the retry / DLQ paths.
"""
from __future__ import annotations

import json
import logging
import random
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Protocol

import httpx

from .retry import PermanentError, TransientError

log = logging.getLogger("orchida.transport")


@dataclass
class SubmissionResult:
    submission_uuid: str


class OrchidaTransport(Protocol):
    def submit(self, company, envelope: str, fmt: str, meta: dict) -> SubmissionResult: ...


class HttpOrchidaClient:
    """Real Orchida API client: OAuth2 client credentials, optional mTLS."""

    def __init__(self, base_url: str, tls_cert: str | None = None, tls_key: str | None = None, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.cert = (tls_cert, tls_key) if tls_cert and tls_key else None
        self._tokens: dict[int, tuple[str, float]] = {}

    def _token(self, company) -> str:
        from .security import decrypt_text

        cached = self._tokens.get(company.id)
        if cached and cached[1] > time.time() + 30:
            return cached[0]
        secret = decrypt_text(company.orchida_client_secret_encrypted) if company.orchida_client_secret_encrypted else ""
        try:
            # httpx ≥0.28 removed `cert` from the top-level API — use a Client so
            # mTLS works across versions.
            with httpx.Client(cert=self.cert, timeout=self.timeout) as client:
                r = client.post(
                    f"{self.base_url}/oauth/token",
                    data={"grant_type": "client_credentials", "client_id": company.orchida_client_id, "client_secret": secret},
                )
        except httpx.TransportError as e:
            raise TransientError(f"OAuth2 token endpoint unreachable: {e}") from e
        if r.status_code >= 500:
            raise TransientError(f"OAuth2 endpoint {r.status_code}")
        if r.status_code != 200:
            raise PermanentError(f"OAuth2 rejected credentials ({r.status_code})")
        data = r.json()
        token = data["access_token"]
        self._tokens[company.id] = (token, time.time() + float(data.get("expires_in", 3600)))
        return token

    def submit(self, company, envelope: str, fmt: str, meta: dict) -> SubmissionResult:
        token = self._token(company)
        try:
            with httpx.Client(cert=self.cert, timeout=self.timeout) as client:
                r = client.post(
                    f"{self.base_url}/api/v1/documents",
                    headers={"Authorization": f"Bearer {token}", "X-Orchida-Company": company.code},
                    json={"format": fmt, "document": envelope, "meta": meta},
                )
        except httpx.TransportError as e:
            raise TransientError(f"Orchida unreachable: {e}") from e
        if r.status_code >= 500:
            raise TransientError(f"Orchida {r.status_code}")
        if r.status_code >= 400:
            raise PermanentError(f"Orchida rejected submission: {r.status_code} {r.text[:300]}")
        return SubmissionResult(submission_uuid=r.json()["submission_uuid"])


class SimulatedOrchida:
    """In-process Orchida + tax-authority simulator (demo mode).

    Scenarios (meta['simulate']):
      ok       -> synced, then accepted
      rejected -> synced, then rejected with an authority error code
      flaky    -> transient 503 on the first 2 attempts, then accepted
      outage   -> always transient failure (exhausts retries -> dead letter)
    """

    def __init__(self, sessions, settings, deliver_callback, inline_callbacks: bool = False):
        self.sessions = sessions
        self.settings = settings
        self.deliver = deliver_callback  # deliver(company_id, event) — signed webhook path
        self.inline = inline_callbacks
        self._tokens: dict[int, tuple[str, float]] = {}
        self._pending: list[tuple[int, dict]] = []  # inline mode: status events drained post-submit

    def issue_token(self, company) -> str:
        cached = self._tokens.get(company.id)
        if cached and cached[1] > time.time():
            return cached[0]
        token = "sim." + uuid.uuid4().hex
        self._tokens[company.id] = (token, time.time() + 3600)
        return token

    def submit(self, company, envelope: str, fmt: str, meta: dict) -> SubmissionResult:
        self.issue_token(company)  # exercise the OAuth2 token path
        scenario = meta.get("simulate", "ok")
        attempt = int(meta.get("attempt", 1))
        if scenario == "outage" or (scenario == "flaky" and attempt <= 2):
            raise TransientError("HTTP 503 — بوابة الهيئة غير متاحة مؤقتاً (محاكاة انقطاع شبكة)")
        # Sanity: envelope must parse in its declared format
        if fmt == "json":
            json.loads(envelope)
        sub_uuid = uuid.uuid4().hex
        self._schedule(company.id, {"type": "document.status", "submission_uuid": sub_uuid, "status": "synced"}, delay_factor=0.4)
        if scenario == "rejected":
            self._schedule(
                company.id,
                {
                    "type": "document.status",
                    "submission_uuid": sub_uuid,
                    "status": "rejected",
                    "code": "ETA-BR-0142",
                    "reason": "الرقم الضريبي للمشتري غير مسجل لدى الهيئة — يرجى التحقق من ملف العميل",
                    "reason_en": "Buyer tax registration is not active at the authority — verify the partner profile",
                },
                delay_factor=1.0,
            )
        else:
            self._schedule(
                company.id,
                {
                    "type": "document.status",
                    "submission_uuid": sub_uuid,
                    "status": "accepted",
                    "authority_ref": f"{company.country_code}-{uuid.uuid4().hex[:10].upper()}",
                },
                delay_factor=1.0,
            )
        return SubmissionResult(submission_uuid=sub_uuid)

    def push_supplier_invoice(self, company_id: int, payload: dict) -> None:
        self._schedule(company_id, {"type": "supplier_invoice", "payload": payload}, delay_factor=0.3)

    def push_alert(self, company_id: int, message: str, message_en: str = "") -> None:
        self._schedule(company_id, {"type": "alert", "message": message, "message_en": message_en}, delay_factor=0.1)

    def drain_inline(self) -> None:
        """Inline mode: deliver queued status callbacks (after the submission
        uuid has been persisted by the orchestrator)."""
        while self._pending:
            cid, ev = self._pending.pop(0)
            self._safe_deliver(cid, ev)

    def _schedule(self, company_id: int, event: dict, delay_factor: float) -> None:
        if self.inline:
            self._pending.append((company_id, event))
            return
        delay = random.uniform(self.settings.sim_latency_min, self.settings.sim_latency_max) * delay_factor
        t = threading.Timer(delay, self._safe_deliver, args=(company_id, event))
        t.daemon = True
        t.start()

    def _safe_deliver(self, company_id: int, event: dict) -> None:
        try:
            self.deliver(company_id, event)
        except Exception:  # noqa: BLE001
            log.exception("Simulated webhook delivery failed")
