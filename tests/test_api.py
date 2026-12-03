import time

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
        "code": "API-EG", "name": "API Test EG", "country_code": "EG", "tax_registration_number": "300125478912"})
    assert r.status_code == 201
    return r.json()


def wait_final(client, doc_id, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get(f"/api/v1/documents/{doc_id}", headers=ADMIN)
        assert r.status_code == 200
        d = r.json()
        if d["state"] in ("accepted", "rejected", "dead_letter", "bill_created"):
            return d
        time.sleep(0.08)
    raise AssertionError(f"document {doc_id} did not finalize: {d['state']}")


def test_health_and_dashboard(client):
    assert client.get("/healthz").json()["ok"] is True
    r = client.get("/")
    assert r.status_code == 200 and "Orchida" in r.text


def test_auth_required(client):
    assert client.get("/api/v1/documents").status_code == 401
    assert client.get("/api/v1/documents", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_full_lifecycle(client, eg):
    key = eg["integration_key"]
    r = client.post("/api/v1/documents", headers={"X-API-Key": key}, json=invoice_payload())
    assert r.status_code == 202
    doc_id = r.json()["document_id"]
    d = wait_final(client, doc_id)
    assert d["state"] == "accepted"
    assert d["archive"]["format"] == "json"
    # archive verification endpoint
    ar = client.get(f"/api/v1/archives/{doc_id}", headers=ADMIN)
    assert ar.status_code == 200 and ar.json()["signature_valid"] is True
    # stats reflect it
    stats = client.get("/api/v1/stats", headers=ADMIN).json()
    assert stats["by_state"].get("accepted", 0) >= 1


def test_rejection_and_resend_api(client, eg):
    key = eg["integration_key"]
    p = invoice_payload(simulate="rejected")
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": key}, json=p).json()["document_id"]
    d = wait_final(client, doc_id)
    assert d["state"] == "rejected"
    dlq = client.get("/api/v1/dead-letter", headers=ADMIN).json()["items"]
    assert any(x["id"] == doc_id for x in dlq)
    r = client.post(f"/api/v1/documents/{doc_id}/resend", headers=ADMIN,
                    json={"corrections": {"partner_vat": "612345678"}})
    assert r.status_code == 200
    d2 = wait_final(client, doc_id)
    assert d2["state"] == "accepted" and d2["id"] == doc_id


def test_validation_failure_via_api(client, eg):
    p = invoice_payload()
    p["partner"]["vat"] = ""
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]}, json=p).json()["document_id"]
    d = wait_final(client, doc_id)
    assert d["state"] == "dead_letter"
    assert d["submission_uuid"] is None


def test_multi_company_isolation(client, eg):
    r = client.post("/api/v1/companies", headers=ADMIN, json={
        "code": "API-AE", "name": "API Test AE", "country_code": "AE", "tax_registration_number": "100234567800003"})
    ae = r.json()
    p = invoice_payload(currency="AED")
    doc_ae = client.post("/api/v1/documents", headers={"X-API-Key": ae["integration_key"]}, json=p).json()["document_id"]
    wait_final(client, doc_ae)
    doc_eg = client.post("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]}, json=invoice_payload(odoo_id=202)).json()["document_id"]
    wait_final(client, doc_eg)
    # EG key must not see AE documents
    r = client.get(f"/api/v1/documents/{doc_ae}", headers={"X-API-Key": eg["integration_key"]})
    assert r.status_code == 403
    listed = client.get("/api/v1/documents", headers={"X-API-Key": eg["integration_key"]}).json()
    assert all(d["company_id"] == eg["id"] for d in listed["items"])
    # EG key cannot query AE company explicitly
    assert client.get(f"/api/v1/documents?company_id={ae['id']}", headers={"X-API-Key": eg["integration_key"]}).status_code == 403
    # admin sees both
    all_docs = client.get("/api/v1/documents", headers=ADMIN).json()
    assert {d["company_id"] for d in all_docs["items"]} >= {eg["id"], ae["id"]}


def test_viewer_role_cannot_post(client, eg):
    # create a viewer key directly through DB via app state
    from connector.models import ApiKey
    from connector.security import generate_api_key, hash_key
    key = generate_api_key()
    with client.app.state.sessions() as s:
        s.add(ApiKey(company_id=eg["id"], role="viewer", label="viewer-test", key_hash=hash_key(key), prefix=key[:12]))
        s.commit()
    assert client.post("/api/v1/documents", headers={"X-API-Key": key}, json=invoice_payload()).status_code == 403
    assert client.get("/api/v1/documents", headers={"X-API-Key": key}).status_code == 200


def test_key_rotation_revokes_old(client, eg):
    old_key = eg["integration_key"]
    r = client.post(f"/api/v1/companies/{eg['id']}/rotate-key", headers=ADMIN)
    assert r.status_code == 200
    new_key = r.json()["integration_key"]
    assert client.get("/api/v1/documents", headers={"X-API-Key": old_key}).status_code == 401
    assert client.get("/api/v1/documents", headers={"X-API-Key": new_key}).status_code == 200


def test_mappings_api(client, eg):
    r = client.get(f"/api/v1/mappings/{eg['id']}", headers=ADMIN)
    assert r.status_code == 200 and r.json()["uom"]
    r = client.put(f"/api/v1/mappings/{eg['id']}", headers=ADMIN, json={
        "kind": "uom", "rules": [{"source": "Units", "target": "H87", "label": "piece", "active": True}]})
    assert r.status_code == 200
    assert next(x for x in r.json()["uom"] if x["source"] == "Units")["target"] == "H87"


def test_webhook_endpoint_hmac(client, eg):
    import json as _json
    from connector.models import Company
    from connector.security import decrypt_text, webhook_signature
    key = eg["integration_key"]
    doc_id = client.post("/api/v1/documents", headers={"X-API-Key": key}, json=invoice_payload()).json()["document_id"]
    d = wait_final(client, doc_id)
    with client.app.state.sessions() as s:
        c = s.get(Company, eg["id"])
        secret = decrypt_text(c.webhook_secret)
    event = {"type": "alert", "message": "اختبار"}
    body = _json.dumps(event, ensure_ascii=False).encode()
    ts = str(int(time.time()))
    sig = webhook_signature(secret, ts, body)
    r = client.post("/api/v1/webhooks/orchida", content=body, headers={
        "X-Orchida-Company": eg["code"], "X-Orchida-Timestamp": ts, "X-Orchida-Signature": sig,
        "Content-Type": "application/json"})
    assert r.status_code == 200
    # forged signature rejected
    r = client.post("/api/v1/webhooks/orchida", content=body, headers={
        "X-Orchida-Company": eg["code"], "X-Orchida-Timestamp": ts, "X-Orchida-Signature": "forged"})
    assert r.status_code == 401


def test_inbound_via_demo_disabled(client, eg):
    # demo endpoints are disabled when demo_mode=False
    assert client.post("/api/v1/demo/generate", headers=ADMIN, json={}).status_code == 400
