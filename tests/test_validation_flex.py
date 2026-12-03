from connector import validation
from connector.models import Company
from connector.orchestrator import normalize
from conftest import invoice_payload


def validate(env, company_id, payload):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        canon, _ = normalize(c, payload)
        return validation.validate_invoice(s, c, canon)


def test_disabled_rule_skipped(env, company):
    p = invoice_payload()
    p["partner"]["vat"] = "BAD-FORMAT"
    assert "buyer_tax_id_format" in [i.code for i in validate(env, company["id"], p)]
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.validation_overrides = {"disabled_rules": ["buyer_tax_id_format"]}
        s.commit()
    assert "buyer_tax_id_format" not in [i.code for i in validate(env, company["id"], p)]


def test_per_document_type_override(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.validation_overrides = {"per_type": {"credit_note": {"require_buyer_tax_for_business": False}}}
        s.commit()
    credit = invoice_payload(move_type="out_refund")
    credit["partner"]["vat"] = ""
    invoice = invoice_payload()
    invoice["partner"]["vat"] = ""
    credit_codes = [i.code for i in validate(env, company["id"], credit)]
    invoice_codes = [i.code for i in validate(env, company["id"], invoice)]
    assert "buyer_tax_id_missing" not in credit_codes  # relaxed for credit notes
    assert "buyer_tax_id_missing" in invoice_codes  # still enforced for invoices


def test_threshold_override(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.validation_overrides = {"buyer_tax_threshold": 999999}
        s.commit()
    p = invoice_payload()
    p["partner"] = {"name": "مستهلك", "vat": "", "type": "person", "country": "EG"}
    assert "buyer_tax_id_missing" not in [i.code for i in validate(env, company["id"], p)]
