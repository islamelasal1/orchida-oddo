"""Multi-channel notifications (roadmap item — now implemented).

Channels: in-app (always), email (SMTP), SMS (HTTP provider). In demo mode
email/SMS are recorded in the outbox so the flow is observable; in production
they are delivered when ORCHIDA_SMTP_* / ORCHIDA_SMS_PROVIDER_URL are set.

Triggers: authority rejection, dead-letter (validation / exhausted retries),
certificate expiry (periodic checker), batch completion.
"""
from __future__ import annotations

import logging
import smtplib
import threading
from datetime import timedelta
from email.mime.text import MIMEText

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit
from .models import Company, Notification, OutboxMessage, utcnow

log = logging.getLogger("orchida.notifications")

DEFAULT_CHANNELS = ["in_app", "email", "sms"]


def notify(
    session: Session,
    ctx,
    company_id: int | None,
    *,
    event_type: str,
    severity: str,
    title: str,
    title_en: str,
    body: str,
    body_en: str,
    document_id: str | None = None,
) -> Notification:
    """Create the in-app notification and fan out to configured channels."""
    company = session.get(Company, company_id) if company_id else None
    channels = (company.notification_channels if company and company.notification_channels else DEFAULT_CHANNELS)
    n = Notification(
        company_id=company_id, document_id=document_id, event_type=event_type, severity=severity,
        title=title, title_en=title_en, body=body, body_en=body_en, channels=list(channels),
    )
    session.add(n)
    audit.record(session, company_id=company_id, document_id=document_id, actor="notifier",
                 action="notification", detail={"event": event_type, "severity": severity, "channels": channels})
    if company is None:
        return n
    if "email" in channels and company.alert_email:
        _send_email(ctx, company, company.alert_email, title_en or title, body_en or body)
    if "sms" in channels and company.alert_phone:
        _send_sms(ctx, company, company.alert_phone, f"{title_en or title}: {(body_en or body)[:120]}")
    return n


def _outbox(session: Session, company: Company, channel: str, recipient: str, subject: str, body: str,
            status: str, response: str | None = None) -> None:
    session.add(OutboxMessage(company_id=company.id, channel=channel, recipient=recipient,
                              subject=subject, body=body, status=status, provider_response=response))


def _channel_session(ctx):
    """Reuse the pipeline's shared session when inside a run; else own one."""
    from .context import current_session

    s = current_session.get()
    if s is not None:
        return s, False
    return ctx.sessions(), True


def _send_email(ctx, company: Company, recipient: str, subject: str, body: str) -> None:
    s = ctx.settings
    session, owns = _channel_session(ctx)
    try:
        if not s.smtp_host:
            _outbox(session, company, "email", recipient, subject, body, "logged", "demo mode — SMTP not configured")
        else:
            try:
                msg = MIMEText(body, "plain", "utf-8")
                msg["Subject"] = f"[Orchida] {subject}"
                msg["From"] = s.smtp_from or "orchida-connector@localhost"
                msg["To"] = recipient
                with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
                    if s.smtp_tls:
                        smtp.starttls()
                    if s.smtp_user:
                        smtp.login(s.smtp_user, s.smtp_password)
                    smtp.send_message(msg)
                _outbox(session, company, "email", recipient, subject, body, "sent")
            except Exception as e:  # noqa: BLE001 — notification failure must never break the pipeline
                log.warning("Email notification failed: %s", e)
                _outbox(session, company, "email", recipient, subject, body, "failed", str(e))
        if owns:
            session.commit()
    finally:
        if owns:
            session.close()


def _send_sms(ctx, company: Company, recipient: str, body: str) -> None:
    s = ctx.settings
    session, owns = _channel_session(ctx)
    try:
        if not s.sms_provider_url:
            _outbox(session, company, "sms", recipient, "", body, "logged", "demo mode — SMS provider not configured")
        else:
            try:
                r = httpx.post(s.sms_provider_url, json={"to": recipient, "message": body},
                               headers={"Authorization": f"Bearer {s.sms_provider_token}"} if s.sms_provider_token else {},
                               timeout=15)
                status = "sent" if r.status_code < 300 else "failed"
                _outbox(session, company, "sms", recipient, "", body, status, f"HTTP {r.status_code}")
            except Exception as e:  # noqa: BLE001
                log.warning("SMS notification failed: %s", e)
                _outbox(session, company, "sms", recipient, "", body, "failed", str(e))
        if owns:
            session.commit()
    finally:
        if owns:
            session.close()


# --- Trigger helpers ---------------------------------------------------------


def notify_rejection(session: Session, ctx, company: Company, doc) -> None:
    notify(session, ctx, company.id, event_type="rejection", severity="error",
           title=f"رفض ضريبي للمستند {doc.name}",
           title_en=f"Tax rejection for {doc.name}",
           body=f"{doc.rejection_code or ''} — {doc.rejection_reason or ''}".strip(" —"),
           body_en=f"{doc.rejection_code or ''} — {doc.rejection_reason or ''}".strip(" —"),
           document_id=doc.id)


def notify_dead_letter(session: Session, ctx, company: Company, doc) -> None:
    notify(session, ctx, company.id, event_type="dead_letter", severity="error",
           title=f"احتجاز المستند {doc.name} في قائمة الرسائل الميتة",
           title_en=f"{doc.name} held in the dead-letter queue",
           body=doc.last_error or "", body_en=doc.last_error or "", document_id=doc.id)


def notify_batch_completed(session: Session, ctx, company: Company, batch, stats: dict) -> None:
    notify(session, ctx, company.id, event_type="batch_completed", severity="info",
           title=f"اكتملت الدفعة «{batch.label or batch.id[:8]}»",
           title_en=f"Batch '{batch.label or batch.id[:8]}' completed",
           body=f"مقبول: {stats.get('accepted', 0)} · مرفوض/محتجز: {stats.get('failed', 0)} · الإجمالي: {stats.get('total', 0)}",
           body_en=f"Accepted: {stats.get('accepted', 0)} · Failed/held: {stats.get('failed', 0)} · Total: {stats.get('total', 0)}")


def check_certificates(ctx, warn_days: int = 30) -> int:
    """Periodic checker: alert once per 24h per company whose cert expires soon."""
    from datetime import date

    from .context import current_session

    sent = 0
    with ctx.sessions() as session:
        token = current_session.set(session)
        try:
            sent = _check_certificates(session, ctx, warn_days)
            session.commit()
        finally:
            current_session.reset(token)
    return sent


def _check_certificates(session: Session, ctx, warn_days: int) -> int:
    from datetime import date

    sent = 0
    for c in session.scalars(select(Company)).all():
        if not c.cert_expires_at:
            continue
        days = (c.cert_expires_at - date.today()).days
        if days > warn_days:
            continue
        recent = session.scalar(
            select(Notification.id).where(
                Notification.company_id == c.id,
                Notification.event_type == "cert_expiry",
                Notification.created_at >= utcnow() - timedelta(hours=24),
            ).limit(1)
        )
        if recent:
            continue
        severity = "error" if days <= 7 else "warning"
        notify(session, ctx, c.id, event_type="cert_expiry", severity=severity,
               title=f"شهادة التوقيع لشركة {c.name} تنتهي خلال {days} يوماً",
               title_en=f"Signing certificate for {c.name} expires in {days} days",
               body="يرجى تجديد الشهادة لتفادي توقف الإرسال للهيئة.",
               body_en="Renew the certificate to avoid submission downtime.")
        sent += 1
    return sent


class CertificateChecker:
    def __init__(self, ctx, interval: float = 300.0):
        self.ctx = ctx
        self.interval = interval
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name="cert-checker")
        self._thread.start()

    def stop(self, timeout: float = 2.0):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)

    def _run(self):
        # first check shortly after startup, then on the interval
        if self._stop.wait(3.0):
            return
        while True:
            try:
                check_certificates(self.ctx)
            except Exception:  # noqa: BLE001
                log.exception("Certificate check failed")
            if self._stop.wait(self.interval):
                return
