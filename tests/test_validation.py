from connector import mapping, validation
from connector.models import Company
from conftest import invoice_payload


def canonical(env, company_id, **kw):
    from connector.orchestrator import normalize

    with env.sessions() as s:
        c = s.get(Company, company_id)
        canon, _ = normalize(c, invoice_payload(**kw))
        return canon


def validate(env, company_id, canon):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        return validation.validate_invoice(s, c, canon)


def test_valid_invoice_passes(env, company):
    issues = validate(env, company["id"], canonical(env, company["id"]))
    assert issues == []


def test_missing_buyer_vat(env, company):
    canon = canonical(env, company["id"])
    canon["partner"]["vat"] = ""
    codes = [i.code for i in validate(env, company["id"], canon)]
    assert "buyer_tax_id_missing" in codes


def test_bad_buyer_vat_format(env, company):
    canon = canonical(env, company["id"])
    canon["partner"]["vat"] = "ABC-123"
    codes = [i.code for i in validate(env, company["id"], canon)]
    assert "buyer_tax_id_format" in codes


def test_unmapped_codes(env, company):
    canon = canonical(env, company["id"])
    canon["lines"][0]["uom"] = "UnknownUnit"
    canon["lines"][0]["tax"] = "mystery_tax"
    canon["payment_method"] = "barter"
    codes = {i.code for i in validate(env, company["id"], canon)}
    assert {"uom_unmapped", "tax_unmapped", "payment_unmapped"} <= codes


def test_totals_mismatch(env, company):
    canon = canonical(env, company["id"])
    canon["amount_total"] = canon["amount_total"] + 50
    codes = [i.code for i in validate(env, company["id"], canon)]
    assert "totals_mismatch" in codes


def test_schema_violation(env, company):
    canon = canonical(env, company["id"])
    canon["lines"] = []  # minItems 1
    codes = [i.code for i in validate(env, company["id"], canon)]
    assert "schema" in codes


def test_wrong_currency(env, company):
    canon = canonical(env, company["id"])
    canon["currency"] = "USD"
    codes = [i.code for i in validate(env, company["id"], canon)]
    assert "currency" in codes


def test_b2c_threshold_override(env, company):
    canon = canonical(env, company["id"])
    canon["partner"] = {"name": "مستهلك", "vat": "", "type": "person", "country": "EG"}
    # Below the Egypt e-invoice threshold.
    assert "buyer_tax_id_missing" not in [i.code for i in validate(env, company["id"], canon)]
    canon["amount_total"] = 25000
    assert "buyer_tax_id_missing" in [i.code for i in validate(env, company["id"], canon)]
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.validation_overrides = {"buyer_tax_threshold": 100000}
        s.commit()
    assert "buyer_tax_id_missing" not in [i.code for i in validate(env, company["id"], canon)]
