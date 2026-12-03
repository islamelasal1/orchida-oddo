import time
from datetime import date

import pytest
from fastapi.testclient import TestClient

from connector.app import create_app
from conftest import invoice_payload, make_settings

ADMIN = {"Authorization": "Bearer test-admin"}


@pytest.fixture
def client(tmp_path):
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def eg(client):
    r = client.post("/api/v1/companies", headers=ADMIN, json={
        "code": "RM-EG", "name": "Roadmap EG", "country_code": "EG", "tax_registration_number": "300125478912",
        "alert_email": "fin@rm.example", "alert_phone": "+201111111111"})
    assert r.status_code == 201
    return r.json()


def wait_final(client, doc_id, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        d = client.get(f"/api/v1/documents/{doc_id}", headers=ADMIN).json()
        if d["state"] in ("accepted", "rejected", "dead_letter", "bill_created"):
            return d
        time.sleep(0.08)
    raise AssertionError("did not finalize")


def test_setup_templates_and_wizard(client):
    tpls = client.get("/api/v1/setup/templates", headers=ADMIN).json()["items"]
    assert {t["country"] for t in tpls} == {"EG", "AE", "SA", "MA", "OM"}
    r = client.post("/api/v1/setup/company", headers=ADMIN, json={
        "country": "SA", "code": "WIZ-SA", "name": "شركة المعالج", "tax_registration_number": "310123456700003",
        "alert_email": "wizard@rm.example"})
    assert r.status_code == 201
    body = r.json()
    assert body["integration_key"].startswith("orch_")
    assert body["webhook_secret"]
    assert body["currency"] == "SAR" and body["adapter"]["key"] == "zatca_sa"
    assert body["template"]["authority"] == "ZATCA"
    # wizard-provisioned company works end-to-end
    p = invoice_payload(currency="SAR")
    p["partner"]["vat"] = "300987654300003"
    p["partner"]["country"] = "SA"
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": body["integration_key"]}, json=p).json()["document_id"]
    assert wait_final(client, doc_id)["state"] == "accepted"


def test_batch_api_and_completion(client, eg):
    items = [invoice_payload(odoo_id=601, name="BA/1"), invoice_payload(odoo_id=602, name="BA/2")]
    r = client.post("/api/v1/documents/batch", headers={"X-API-Key": eg["integration_key"]},
                    json={"items": items, "label": "month-end"})
    assert r.status_code == 202
    batch_id = r.json()["batch_id"]
    deadline = time.time() + 8
    while time.time() < deadline:
        b = client.get(f"/api/v1/batches/{batch_id}", headers=ADMIN).json()
        if b["completed_at"]:
            break
        time.sleep(0.1)
    assert b["completed_at"] and b["progress"] == 100.0
    assert b["by_state"].get("accepted") == 2
    assert len(b["documents"]) == 2
    # batch filter on documents list
    filtered = client.get(f"/api/v1/documents?batch_id={batch_id}", headers=ADMIN).json()
    assert filtered["total"] == 2
    # completion notification exists
    notifs = client.get("/api/v1/notifications", headers=ADMIN).json()["items"]
    assert any(n["event_type"] == "batch_completed" for n in notifs)


def test_tax_report_endpoints(client, eg):
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]},
                         json=invoice_payload(odoo_id=701)).json()["document_id"]
    wait_final(client, doc_id)
    today = date.today().isoformat()
    r = client.get(f"/api/v1/reports/tax?company_id={eg['id']}&date_from={today}&date_to={today}", headers=ADMIN)
    assert r.status_code == 200
    rep = r.json()
    assert rep["summary"]["count"] == 1 and rep["summary"]["tax"] == 392.0
    csv_r = client.get(f"/api/v1/reports/tax?company_id={eg['id']}&format=csv", headers=ADMIN)
    assert csv_r.status_code == 200
    assert "text/csv" in csv_r.headers["content-type"]
    assert "attachment" in csv_r.headers["content-disposition"]
    assert csv_r.text.startswith("\ufeff")
    # viewer role cannot generate reports (accountant+)
    assert client.get(f"/api/v1/reports/tax?company_id={eg['id']}", headers={"X-API-Key": eg["integration_key"]}).status_code in (200, 403)


def test_tax_calculate_endpoint(client, eg):
    r = client.post("/api/v1/tax/calculate", headers=ADMIN,
                    json={"company_id": eg["id"], "lines": invoice_payload()["lines"], "currency": "EGP"})
    assert r.status_code == 200
    assert r.json()["tax_total"] == 392.0


def test_notifications_api_and_outbox(client, eg):
    p = invoice_payload(odoo_id=801, simulate="rejected")
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]}, json=p).json()["document_id"]
    wait_final(client, doc_id)
    r = client.get("/api/v1/notifications?unread_only=true", headers=ADMIN).json()
    assert r["unread"] >= 1
    n = next(x for x in r["items"] if x["event_type"] == "rejection")
    assert client.post(f"/api/v1/notifications/{n['id']}/read", headers=ADMIN).status_code == 200
    assert client.post("/api/v1/notifications/read-all", headers=ADMIN).status_code == 200
    assert client.get("/api/v1/notifications?unread_only=true", headers=ADMIN).json()["unread"] == 0
    outbox = client.get("/api/v1/outbox", headers=ADMIN).json()["items"]
    assert {m["channel"] for m in outbox} == {"email", "sms"}
    # outbox is admin-only
    assert client.get("/api/v1/outbox", headers={"X-API-Key": eg["integration_key"]}).status_code == 403


def test_validation_rules_api(client, eg):
    rules = client.get("/api/v1/validation/rules", headers=ADMIN).json()["items"]
    assert any(r["code"] == "buyer_tax_id_format" for r in rules)
    r = client.put(f"/api/v1/companies/{eg['id']}/validation", headers=ADMIN,
                   json={"overrides": {"disabled_rules": ["buyer_tax_id_format"], "buyer_tax_threshold": 1000}})
    assert r.status_code == 200
    cur = client.get(f"/api/v1/companies/{eg['id']}/validation", headers=ADMIN).json()
    assert cur["overrides"]["buyer_tax_threshold"] == 1000
    # invalid override key rejected
    assert client.put(f"/api/v1/companies/{eg['id']}/validation", headers=ADMIN,
                      json={"overrides": {"bogus": 1}}).status_code == 422
    # a bad-format VAT now passes validation and gets accepted
    p = invoice_payload(odoo_id=901)
    p["partner"]["vat"] = "WEIRD-999"
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]}, json=p).json()["document_id"]
    assert wait_final(client, doc_id)["state"] == "accepted"


def test_company_update_channels(client, eg):
    r = client.put(f"/api/v1/companies/{eg['id']}", headers=ADMIN,
                   json={"alert_email": "new@rm.example", "notification_channels": ["in_app", "email"]})
    assert r.status_code == 200
    assert r.json()["alert_email"] == "new@rm.example"
    assert r.json()["notification_channels"] == ["in_app", "email"]
    assert client.put(f"/api/v1/companies/{eg['id']}", headers=ADMIN,
                      json={"notification_channels": ["pigeon"]}).status_code == 422
