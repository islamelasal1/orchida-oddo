"""Research-backed compliance audit fixes (round 7).

Each test pins a correctness fix verified against the authorities' published
specifications (ETA SDK, ZATCA Phase 2, UAE PINT AE, Morocco DGI, Oman OTA).
"""
import json

from connector import adapters, mapping, validation
from connector.models import Company
from connector.orchestrator import attach_mapped_codes, normalize
from conftest import invoice_payload


def _envelope(env, company_id, **kw):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        canon, _ = normalize(c, invoice_payload(**kw))
        canon = attach_mapped_codes(s, c, canon)
        return adapters.get(c.adapter_key).transform(canon, c)


# --- Egypt ETA tax types & subtypes (sdk.invoicing.eta.gov.eg/codes/tax-types) ---

def test_eg_exemption_codes_are_t1_subtypes():
    # Zero/exempt/non-taxable/free-zone are T1 with a subType, NOT T4/T5/T6/Z1.
    for key in ("zero", "exempt", "non_taxable", "free_zone"):
        assert mapping.TAX_CODES["EG"][key][0] == "T1"
    assert mapping.tax_subtype("EG", "standard_vat") == "V009"
    assert mapping.tax_subtype("EG", "zero") == "V001"
    assert mapping.tax_subtype("EG", "free_zone") == "V002"
    assert mapping.tax_subtype("EG", "exempt") == "V003"
    assert mapping.tax_subtype("EG", "non_taxable") == "V004"
    # Real WHT / stamping tax types are available under their proper codes.
    assert mapping.TAX_CODES["EG"]["withholding"][0] == "T4"
    assert mapping.TAX_CODES["EG"]["stamp_percentage"][0] == "T5"
    assert mapping.TAX_CODES["EG"]["stamp_fixed"][0] == "T6"


def test_eg_exempt_line_envelope(env, company):
    env_doc = _envelope(env, company["id"], lines=[
        {"name": "سلعة معفاة", "product_code": "EG-6223001234567", "uom": "Units",
         "quantity": 1, "unit_price": 1000.0, "discount_pct": 0, "tax": "exempt"}])
    doc = json.loads(env_doc)
    ti = doc["invoiceLines"][0]["taxableItems"][0]
    assert ti["taxType"] == "T1" and ti["subType"] == "V003" and ti["rate"] == 0.0
    assert doc["invoiceLines"][0]["unitType"] == "EA"


# --- UAE PINT AE tax category codes ---

def test_ae_reverse_charge_code():
    assert mapping.TAX_CODES["AE"]["reverse_charge"][0] == "AE"  # not "RC"
    assert mapping.TAX_CODES["AE"]["margin"][0] == "N"


# --- Morocco ICE (Art. 145 CGI; 15 digits, Mod-97 informational) ---

def test_ice_checksum_formula():
    # Worked example: enterprise 001522585 + branch 0000 → check key 66.
    assert validation.ice_checksum_valid("001522585000066") is True
    assert validation.ice_checksum_valid("001522585000067") is False
    assert validation.ice_checksum_valid("12345678") is False  # 8-digit IF, not an ICE


def test_ma_accepts_if_and_ice(env, company_ma):
    import re
    pat = validation.TAX_ID_PATTERNS["MA"]
    assert re.match(pat, "12345678")          # IF (8 digits)
    assert re.match(pat, "001522585000066")   # ICE (15 digits)
    assert not re.match(pat, "455128901")     # 9 digits is neither


def test_ma_invoice_with_ice_buyer_passes(env, company_ma):
    from connector.orchestrator import normalize
    with env.sessions() as s:
        c = s.get(Company, company_ma["id"])
        canon, _ = normalize(c, invoice_payload(
            currency="MAD",
            partner={"name": "Client MA", "vat": "001522585000066", "type": "business", "country": "MA"}))
        issues = validation.validate_invoice(s, c, canon)
    assert issues == []


# --- Per-country legal archive retention ---

def test_retention_per_country():
    assert mapping.retention_years("MA", 7) == 10   # DGI Art. 211 CGI
    assert mapping.retention_years("OM", 7) == 10   # OTA movable property
    assert mapping.retention_years("EG", 7) == 7
    assert mapping.retention_years("AE", 7) == 7
    assert mapping.retention_years("SA", 7) == 7
    assert mapping.retention_years("MA", 12) == 12  # never below the configured default


def test_correct_legacy_eg_codes(env, company):
    from connector.models import MappingRule
    # Simulate a company seeded by an older release (exempt → T6, zero → Z1).
    with env.sessions() as s:
        for source, old in (("exempt", "T6"), ("zero", "Z1"), ("non_taxable", "T4")):
            rule = s.query(MappingRule).filter_by(company_id=company["id"], kind="tax", source=source).one()
            rule.target = old
        s.commit()
    with env.sessions() as s:
        fixes = mapping.correct_legacy_codes(s)
        s.commit()
        assert fixes >= 3
    with env.sessions() as s:
        for source in ("exempt", "zero", "non_taxable"):
            rule = s.query(MappingRule).filter_by(company_id=company["id"], kind="tax", source=source).one()
            assert rule.target == "T1"
    # Idempotent: a second run finds nothing to fix.
    with env.sessions() as s:
        assert mapping.correct_legacy_codes(s) == 0


def test_ma_archive_retention_10y(env, company_ma):
    from connector import orchestrator
    from connector.models import Archive
    from conftest import drain_jobs
    with env.sessions() as s:
        c = s.get(Company, company_ma["id"])
        orchestrator.create_outbound(s, env.ctx, c, invoice_payload(
            odoo_id=900, name="MA/001", currency="MAD",
            partner={"name": "Client MA", "vat": "001522585000066", "type": "business", "country": "MA"}))
        s.commit()
    drain_jobs(env)
    with env.sessions() as s:
        arch = s.query(Archive).order_by(Archive.signed_at.desc()).first()
        assert arch is not None and arch.retention_years == 10


# --- Authority document rules added in round 7 -------------------------------

def test_sa_credit_note_requires_reference_and_reason(env, company_sa):
    with env.sessions() as s:
        c = s.get(Company, company_sa["id"])
        canon, _ = normalize(c, invoice_payload(move_type="out_refund", currency="SAR"))
        codes = {i.code for i in validation.validate_invoice(s, c, canon)}
        assert "sa_note_reference" in codes and "sa_note_reason" in codes
        canon2, _ = normalize(c, invoice_payload(
            move_type="out_refund", currency="SAR",
            original_invoice="INV/2026/00001", reason="Goods returned after supply"))
        codes2 = {i.code for i in validation.validate_invoice(s, c, canon2)}
        assert "sa_note_reference" not in codes2 and "sa_note_reason" not in codes2


def test_om_issue_window_rule(env):
    from datetime import date, timedelta
    from connector.demo import provision_company
    with env.sessions() as s:
        c, _ = provision_company(s, {
            "code": "TEST-OM", "name": "Test OM", "country_code": "OM",
            "tax_registration_number": "OM12345678", "currency": "OMR", "cert_days": 300})
        s.commit()
        cid = c.id
    partner = {"name": "عميل عُماني", "vat": "OM12345678", "type": "business", "country": "OM"}
    with env.sessions() as s:
        c = s.get(Company, cid)
        late = (date.today() - timedelta(days=20)).isoformat()
        canon, _ = normalize(c, invoice_payload(currency="OMR", delivery_date=late, partner=partner))
        assert "om_issue_window" in {i.code for i in validation.validate_invoice(s, c, canon)}
        canon2, _ = normalize(c, invoice_payload(
            currency="OMR", delivery_date=date.today().isoformat(), partner=partner))
        assert "om_issue_window" not in {i.code for i in validation.validate_invoice(s, c, canon2)}


def test_eg_fx_rate_rule(env, company):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        canon, _ = normalize(c, invoice_payload(currency="USD"))
        codes = {i.code for i in validation.validate_invoice(s, c, canon)}
        assert "eg_fx_rate" in codes
        canon2, _ = normalize(c, invoice_payload(currency="USD", currency_exchange_rate=48.5))
        assert "eg_fx_rate" not in {i.code for i in validation.validate_invoice(s, c, canon2)}


def test_correct_legacy_ma_codes(env, company_ma):
    from connector.models import MappingRule
    with env.sessions() as s:
        for kind, source, old in (("tax", "standard_vat", "TVA20"), ("tax", "exempt", "EXON"),
                                  ("payment", "cash", "01"), ("payment", "credit", "02")):
            rule = s.query(MappingRule).filter_by(
                company_id=company_ma["id"], kind=kind, source=source).one()
            rule.target = old
        s.commit()
    with env.sessions() as s:
        assert mapping.correct_legacy_codes(s) >= 4
        s.commit()
    with env.sessions() as s:
        assert s.query(MappingRule).filter_by(
            company_id=company_ma["id"], kind="tax", source="standard_vat").one().target == "S"
        assert s.query(MappingRule).filter_by(
            company_id=company_ma["id"], kind="payment", source="cash").one().target == "10"
    with env.sessions() as s:
        assert mapping.correct_legacy_codes(s) == 0
