from datetime import date, timedelta

from sqlalchemy import select

from connector import notifications, orchestrator
from connector.models import Company, Notification, OutboxMessage
from conftest import drain_jobs, invoice_payload


def test_rejection_fans_out_to_all_channels(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload(simulate="rejected"))
        s.commit()
    drain_jobs(env)
    with env.sessions() as s:
        n = s.scalar(select(Notification).where(Notification.event_type == "rejection"))
        assert n is not None and n.severity == "error" and n.company_id == company["id"]
        assert set(n.channels) == {"in_app", "email", "sms"}
        outbox = s.scalars(select(OutboxMessage)).all()
        channels = {m.channel for m in outbox}
        assert channels == {"email", "sms"}
        assert all(m.status == "logged" for m in outbox)  # demo outbox
        assert any(m.recipient == "finance@test.example" for m in outbox)
        assert any(m.recipient == "+201000000000" for m in outbox)


def test_dead_letter_notification(env, company):
    p = invoice_payload()
    p["partner"]["vat"] = ""
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        orchestrator.create_outbound(s, env.ctx, c, p)
        s.commit()
    drain_jobs(env)
    with env.sessions() as s:
        n = s.scalar(select(Notification).where(Notification.event_type == "dead_letter"))
        assert n is not None and "الرقم الضريبي" in n.body


def test_certificate_checker_dedup(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.cert_expires_at = date.today() + timedelta(days=10)
        s.commit()
    assert notifications.check_certificates(env.ctx) == 1
    assert notifications.check_certificates(env.ctx) == 0  # once per 24h
    with env.sessions() as s:
        n = s.scalar(select(Notification).where(Notification.event_type == "cert_expiry"))
        assert n.severity == "warning" and "10" in n.title


def test_channel_selection_respected(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.notification_channels = ["in_app"]  # email/sms disabled
        doc = orchestrator.create_outbound(s, env.ctx, c, invoice_payload(simulate="rejected"))
        s.commit()
    drain_jobs(env)
    with env.sessions() as s:
        assert s.scalar(select(Notification).where(Notification.event_type == "rejection")) is not None
        assert len(s.scalars(select(OutboxMessage)).all()) == 0
