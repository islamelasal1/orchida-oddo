"""Round 8 — Egypt-first defaults + full Egyptian business support.

Egypt is the default country the whole program opens on; switching country is a
Settings option. Any Egyptian business can onboard via the ISIC activity catalog
and business profiles, with a partial ETA tax mapping and per-line percentage
rate overrides. See docs/EGYPT_LIMITATIONS.md for unsupported cases.
"""
import json

import pytest
from fastapi.testclient import TestClient

from connector import adapters, app_settings, egypt, mapping
from connector.app import create_app
from connector.models import Company
from connector.orchestrator import attach_mapped_codes, normalize
from conftest import invoice_payload, make_settings

ADMIN = {"X-API-Key": "test-admin"}


@pytest.fixture
def client(tmp_path):
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as c:
        yield c


def _envelope(env, company_id, **kw):
    with env.sessions() as s:
        c = s.get(Company, company_id)
        canon, _ = normalize(c, invoice_payload(**kw))
        canon = attach_mapped_codes(s, c, canon)
        return adapters.get(c.adapter_key).transform(canon, c)


# --- Egypt business catalog --------------------------------------------------

def test_eg_activity_catalog_covers_all_sectors():
    cat = egypt.catalog()
    assert cat["country"] == "EG"
    # Every sector has at least one activity, and every activity has a valid
    # 4-digit ISIC code + bilingual labels + a known sector.
    sector_keys = {s["key"] for s in cat["sectors"]}
    assert len(sector_keys) >= 12
    used = {a["sector"] for a in cat["activities"]}
    assert used == sector_keys  # all sectors represented
    for a in cat["activities"]:
        assert a["code"].isdigit() and len(a["code"]) == 4
        assert a["ar"] and a["en"] and a["sector"] in sector_keys
    assert len(cat["activities"]) >= 80


def test_eg_business_profiles_valid():
    cat = egypt.catalog()
    activity_codes = {a["code"] for a in cat["activities"]}
    tax_keys = set(mapping.TAX_CODES["EG"])
    assert len(cat["profiles"]) >= 15
    for p in cat["profiles"]:
        assert p["activity_code"] in activity_codes  # profile maps to a real activity
        assert p["taxes"] and all(t in tax_keys for t in p["taxes"])
        assert p["ar"] and p["en"] and p["buyer_tax_threshold"] > 0
    # Key Egyptian business types are present.
    keys = {p["key"] for p in cat["profiles"]}
    for k in ("manufacturing", "contracting", "healthcare", "education", "export",
              "free_zone", "restaurant", "hotel_tourism", "retail", "it_software"):
        assert k in keys


# --- Egyptian tax regime -----------------------------------------------------

def test_eg_reduced_5_production_rate():
    # 5% on production machinery/equipment/medical devices → T1 / V010.
    assert mapping.TAX_CODES["EG"]["reduced_5"][0] == "T1"
    assert mapping.TAX_CODES["EG"]["reduced_5"][1] == 5.0
    assert mapping.tax_subtype("EG", "reduced_5") == "V010"


def test_eg_reduced_5_envelope(env, company):
    doc = json.loads(_envelope(env, company["id"], lines=[
        {"name": "آلة إنتاج", "uom": "Units", "quantity": 1, "unit_price": 1000.0,
         "discount_pct": 0, "tax": "reduced_5"}]))
    ti = doc["invoiceLines"][0]["taxableItems"][0]
    assert ti["taxType"] == "T1" and ti["subType"] == "V010" and ti["rate"] == 5.0
    assert ti["amount"] == 50.0


def test_eg_sector_levies_available():
    for key, code, subtype in (("entertainment", "T7", "Ent01"), ("service_charge", "T9", "SC01"),
                      ("municipality_fee", "T10", "Mn01"), ("resource_fee", "T8", "RD01")):
        assert mapping.TAX_CODES["EG"][key][0] == code
        assert mapping.tax_subtype("EG", key) == subtype


def test_eg_per_line_rate_override_schedule_tax(env, company):
    # Schedule tax (T2) rate varies by product → supplied per line.
    doc = json.loads(_envelope(env, company["id"], lines=[
        {"name": "سلعة جدول", "uom": "Units", "quantity": 2, "unit_price": 500.0,
         "discount_pct": 0, "tax": "table_percentage", "tax_rate": 8}]))
    ti = doc["invoiceLines"][0]["taxableItems"][0]
    assert ti["taxType"] == "T2" and ti["rate"] == 8 and ti["amount"] == 80.0


def test_eg_per_line_rate_override_service_charge(env, company):
    # Service charge (T9) at 12%, percentage subtype SC01.
    doc = json.loads(_envelope(env, company["id"], lines=[
        {"name": "خدمة فندقية", "uom": "Units", "quantity": 1, "unit_price": 1000.0,
         "discount_pct": 0, "tax": "service_charge", "tax_rate": 12}]))
    ti = doc["invoiceLines"][0]["taxableItems"][0]
    assert ti["taxType"] == "T9" and ti["rate"] == 12 and ti["amount"] == 120.0
    assert ti["subType"] == "SC01"


def test_line_rate_helper():
    assert mapping.line_rate("EG", {"tax": "standard_vat"}) == 14.0
    assert mapping.line_rate("EG", {"tax": "table_percentage", "tax_rate": 8}) == 8.0
    assert mapping.line_rate("EG", {"tax": "service_charge", "tax_rate": 12}) == 12.0
    assert mapping.line_rate("EG", {"tax": "standard_vat", "tax_rate": None}) == 14.0


def test_per_line_rate_totals_consistent(env, company):
    # Validation totals must honor the per-line override (no totals_mismatch).
    from connector import validation
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        canon, _ = normalize(c, invoice_payload(lines=[
            {"name": "سلعة", "uom": "Units", "quantity": 1, "unit_price": 1000.0,
             "discount_pct": 0, "tax": "service_charge", "tax_rate": 12}]))
        codes = {i.code for i in validation.validate_invoice(s, c, canon)}
        assert "totals_mismatch" not in codes
        assert canon["amount_tax"] == 120.0


# --- Default country (Egypt) + settings --------------------------------------

def test_default_country_is_egypt(client):
    r = client.get("/api/v1/settings/app", headers=ADMIN)
    assert r.status_code == 200
    body = r.json()
    assert body["default_country"] == "EG"
    assert "EG" in body["supported_countries"]


def test_default_country_switch_and_persist(client):
    # Switch to Saudi Arabia, then back to Egypt; persists across reads.
    r = client.put("/api/v1/settings/app", headers=ADMIN, json={"default_country": "SA"})
    assert r.status_code == 200 and r.json()["default_country"] == "SA"
    assert client.get("/api/v1/settings/app", headers=ADMIN).json()["default_country"] == "SA"
    r = client.put("/api/v1/settings/app", headers=ADMIN, json={"default_country": "EG"})
    assert r.json()["default_country"] == "EG"
    assert client.get("/api/v1/settings/app", headers=ADMIN).json()["default_country"] == "EG"


def test_default_country_invalid_rejected(client):
    r = client.put("/api/v1/settings/app", headers=ADMIN, json={"default_country": "XX"})
    assert r.status_code == 422
    # Unchanged after a rejected switch.
    assert client.get("/api/v1/settings/app", headers=ADMIN).json()["default_country"] == "EG"


def test_default_country_requires_admin(client):
    # A viewer/integration key cannot change the default country.
    r = client.put("/api/v1/settings/app", headers={"X-API-Key": "not-admin"}, json={"default_country": "SA"})
    assert r.status_code in (401, 403)


def test_default_company_is_egyptian(client):
    # Provision an EG company; the settings default_company_id points to it.
    r = client.post("/api/v1/companies", headers=ADMIN, json={
        "code": "DEF-EG", "name": "Default EG", "country_code": "EG", "tax_registration_number": "300125478912"})
    assert r.status_code == 201
    cid = r.json()["id"]
    body = client.get("/api/v1/settings/app", headers=ADMIN).json()
    assert body["default_company_id"] == cid


def test_backfill_new_tax_keys_for_existing_company(env, company):
    # A company provisioned before reduced_5 existed lacks its mapping row;
    # backfill_defaults installs the missing key idempotently.
    from connector.models import MappingRule
    with env.sessions() as s:
        rule = s.query(MappingRule).filter_by(company_id=company["id"], kind="tax", source="reduced_5").one()
        s.delete(rule)
        s.commit()
    with env.sessions() as s:
        assert mapping.resolve(s, company["id"], "tax", "reduced_5") is None
        added = mapping.backfill_defaults(s)
        s.commit()
        assert added >= 1
        assert mapping.resolve(s, company["id"], "tax", "reduced_5") == "T1"
    with env.sessions() as s:
        assert mapping.backfill_defaults(s) == 0  # idempotent


def test_settings_app_seed_idempotent(env):
    with env.sessions() as s:
        first = app_settings.seed_default_country(s, env.settings)
        s.commit()
        assert first == "EG"
    with env.sessions() as s:
        app_settings.set_default_country(s, "AE")
        s.commit()
    with env.sessions() as s:
        # Re-seeding does not overwrite an explicit choice.
        assert app_settings.seed_default_country(s, env.settings) == "AE"


# --- Setup wizard with an Egypt business profile -----------------------------

def test_setup_eg_business_catalog_endpoint(client):
    r = client.get("/api/v1/setup/eg-business", headers=ADMIN)
    assert r.status_code == 200
    body = r.json()
    assert body["country"] == "EG" and len(body["profiles"]) >= 15 and len(body["activities"]) >= 80


def test_setup_company_with_business_profile(client):
    r = client.post("/api/v1/setup/company", headers=ADMIN, json={
        "country": "EG", "code": "WIZ-MFG", "name": "مصنع الاختبار",
        "tax_registration_number": "300125478912", "business_profile": "manufacturing"})
    assert r.status_code == 201
    # Manufacturing profile → activity 1079.
    assert r.json()["activity_code"] == "1079"


def test_setup_company_explicit_activity_wins(client):
    r = client.post("/api/v1/setup/company", headers=ADMIN, json={
        "country": "EG", "code": "WIZ-HOSP", "name": "فندق الاختبار",
        "tax_registration_number": "300125478912", "business_profile": "hotel_tourism",
        "activity_code": "5510"})
    assert r.status_code == 201 and r.json()["activity_code"] == "5510"


def test_setup_company_unknown_profile_rejected(client):
    r = client.post("/api/v1/setup/company", headers=ADMIN, json={
        "country": "EG", "code": "WIZ-BAD", "name": "خطأ",
        "tax_registration_number": "300125478912", "business_profile": "nonexistent"})
    assert r.status_code == 422


def test_setup_company_accepts_activity_outside_curated_catalog(client):
    # ETA's catalog includes 0112 (rice cultivation), absent from our sample.
    assert egypt.activity("0112") is None
    r = client.post("/api/v1/setup/company", headers=ADMIN, json={
        "country": "EG", "code": "WIZ-RICE", "name": "Rice",
        "tax_registration_number": "300125478912", "business_profile": "agriculture",
        "activity_code": "0112"})
    assert r.status_code == 201 and r.json()["activity_code"] == "0112"
    config = client.get(f"/api/v1/companies/{r.json()['id']}/validation", headers=ADMIN).json()
    assert config["overrides"]["buyer_tax_threshold"] == 25000.0
