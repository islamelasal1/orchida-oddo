import time
import uuid
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from connector.config import Settings
from connector.db import Base, make_engine, make_sessionmaker
from connector.demo import provision_company
from connector.models import Company, Job
from connector.odoo_client import SimulatedOdoo
from connector.orchida_client import SimulatedOrchida
from connector.orchestrator import Context, process_job
from connector.queue import claim_next
from connector.security import init_crypto
from connector.webhooks import deliver_local

EG_SPEC = {
    "code": "TEST-EG", "name": "شركة الاختبار", "legal_name": "Test Co",
    "country_code": "EG", "tax_registration_number": "300125478912", "currency": "EGP",
    "cert_days": 300,
    "alert_email": "finance@test.example", "alert_phone": "+201000000000",
}
AE_SPEC = {
    "code": "TEST-AE", "name": "Test AE", "legal_name": "Test AE LLC",
    "country_code": "AE", "tax_registration_number": "100234567800003", "currency": "AED",
    "cert_days": 300,
}
SA_SPEC = {
    "code": "TEST-SA", "name": "Test SA", "legal_name": "Test SA Co",
    "country_code": "SA", "tax_registration_number": "300125478900003", "currency": "SAR",
    "cert_days": 300,
    # ZATCA national address (KSA-3): 4-digit building/plot, 5-digit postal.
    "street": "King Fahd Road", "building_number": "2322", "district": "Olaya",
    "city": "Riyadh", "region": "Riyadh Region", "postal_code": "12333",
    "plot_identification": "2322",
}
MA_SPEC = {
    "code": "TEST-MA", "name": "Test MA", "legal_name": "Test MA SARL",
    "country_code": "MA", "tax_registration_number": "12345678", "currency": "MAD",
    "cert_days": 300,
}


def make_settings(tmp_path, **kw):
    s = Settings(
        data_dir=tmp_path, demo_mode=False, autopilot=False, transport="sim", sim_inline=True,
        admin_token="test-admin", retry_base_seconds=0.01, retry_max_attempts=3, worker_count=1,
        poll_interval=0.05, **kw,
    )
    return s.finalize()


@pytest.fixture
def env(tmp_path):
    settings = make_settings(tmp_path)
    init_crypto(settings.fernet_key)
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)
    ctx = Context(settings=settings, sessions=sessions, orchida=None, odoo=None)
    ctx.orchida = SimulatedOrchida(sessions, settings, lambda cid, ev: deliver_local(ctx, cid, ev), inline_callbacks=True)
    ctx.odoo = SimulatedOdoo(sessions)
    return SimpleNamespace(settings=settings, sessions=sessions, ctx=ctx, engine=engine)


@pytest.fixture
def company(env):
    with env.sessions() as s:
        c, key = provision_company(s, EG_SPEC)
        s.commit()
        return {"id": c.id, "key": key, "code": c.code}


@pytest.fixture
def company_ae(env):
    with env.sessions() as s:
        c, key = provision_company(s, AE_SPEC)
        s.commit()
        return {"id": c.id, "key": key, "code": c.code}


@pytest.fixture
def company_sa(env):
    with env.sessions() as s:
        c, key = provision_company(s, SA_SPEC)
        s.commit()
        return {"id": c.id, "key": key, "code": c.code}


@pytest.fixture
def company_ma(env):
    with env.sessions() as s:
        c, key = provision_company(s, MA_SPEC)
        s.commit()
        return {"id": c.id, "key": key, "code": c.code}


def invoice_payload(**kw):
    base = {
        "odoo_id": kw.pop("odoo_id", 101),
        "move_type": "out_invoice",
        "name": kw.pop("name", f"INV/{uuid.uuid4().hex[:6].upper()}"),
        "invoice_date": date.today().isoformat(),
        "due_date": (date.today() + timedelta(days=30)).isoformat(),
        "currency": "EGP",
        "payment_method": "credit",
        "partner": {"odoo_id": 5, "name": "شراء موحد", "vat": "455128901", "type": "business", "country": "EG"},
        "lines": [
            {"name": "جهاز نقاط بيع", "product_code": "EG-6223001234567", "uom": "Units",
             "quantity": 2, "unit_price": 1000.0, "discount_pct": 10, "tax": "standard_vat"},
            {"name": "ورق حراري", "product_code": "EG-6223009988776", "uom": "Box",
             "quantity": 5, "unit_price": 200.0, "discount_pct": 0, "tax": "standard_vat"},
        ],
    }
    base.update(kw)
    return base


def drain_jobs(env, max_passes: int = 60):
    """Synchronously process the durable queue until empty (incl. backoff waits)."""
    for _ in range(max_passes):
        processed = False
        with env.sessions() as s:
            while True:
                job = claim_next(s, "test-worker")
                if job is None:
                    break
                process_job(s, job, "test-worker", env.ctx)
                s.commit()
                processed = True
        with env.sessions() as s:
            remaining = s.scalar(select(Job.id).where(Job.state.in_(["pending", "running"])).limit(1))
        if remaining is None:
            return
        if not processed:
            time.sleep(0.02)
    raise AssertionError("queue did not drain")
