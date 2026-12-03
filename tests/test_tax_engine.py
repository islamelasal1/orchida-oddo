from connector import tax_engines
from connector.models import Company
from connector.orchestrator import normalize
from conftest import invoice_payload


def test_eg_breakdown(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        canon, _ = normalize(c, invoice_payload())
        b = tax_engines.compute_local(c, canon)
    assert b["mode"] == "local" and b["authority"] == "EG"
    assert b["net_total"] == 2800.0
    assert b["tax_total"] == 392.0
    assert b["gross_total"] == 3192.0
    assert b["discount_total"] == 200.0
    assert b["totals_by_code"][0]["code"] == "T1"
    assert b["totals_by_code"][0]["rate"] == 14.0
    assert len(b["lines"]) == 2


def test_ae_breakdown(env, company_ae):
    with env.sessions() as s:
        c = s.get(Company, company_ae["id"])
        canon, _ = normalize(c, invoice_payload(currency="AED"))
        b = tax_engines.compute_local(c, canon)
    assert b["tax_total"] == 140.0  # 5% of 2800
    assert b["totals_by_code"][0]["code"] == "S"


def test_remote_fallback(env, company):
    env.settings.tax_engine_url = "http://127.0.0.1:1"  # unreachable -> local fallback
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        canon, _ = normalize(c, invoice_payload())
        b = tax_engines.compute(env.ctx, c, canon)
    assert b["mode"] == "local" and b["tax_total"] == 392.0
    env.settings.tax_engine_url = ""
