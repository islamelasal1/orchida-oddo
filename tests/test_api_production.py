import time

import pytest
from fastapi.testclient import TestClient

from connector.app import create_app
from conftest import invoice_payload, make_settings

ADMIN = {"X-API-Key": "test-admin"}


@pytest.fixture
def client(tmp_path):
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def eg(client):
    r = client.post("/api/v1/companies", headers=ADMIN, json={
        "code": "PR-EG", "name": "Prod EG", "country_code": "EG", "tax_registration_number": "300125478912"})
    return r.json()


def wait_final(client, doc_id, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        d = client.get(f"/api/v1/documents/{doc_id}", headers=ADMIN).json()
        if d["state"] in ("accepted", "rejected", "dead_letter"):
            return d
        time.sleep(0.08)
    raise AssertionError("not finalized")


def test_idempotent_post_no_duplicate(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    p = invoice_payload(odoo_id=1001)
    r1 = client.post("/api/v1/documents", headers=key, json=p)
    assert r1.status_code == 202 and r1.json()["duplicate"] is False
    doc_id = r1.json()["document_id"]
    wait_final(client, doc_id)
    # replay the exact same Odoo move
    r2 = client.post("/api/v1/documents", headers=key, json=p)
    assert r2.status_code == 200 and r2.json()["duplicate"] is True
    assert r2.json()["document_id"] == doc_id
    listed = client.get("/api/v1/documents", headers=ADMIN).json()
    assert listed["total"] == 1  # no duplicate record


def test_replay_of_rejected_move_resends_same_record(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    p = invoice_payload(odoo_id=1002, simulate="rejected")
    doc_id = client.post("/api/v1/documents", headers=key, json=p).json()["document_id"]
    assert wait_final(client, doc_id)["state"] == "rejected"
    r2 = client.post("/api/v1/documents", headers=key, json=p)
    assert r2.status_code == 200 and r2.json()["duplicate"] is True
    assert r2.json()["document_id"] == doc_id
    assert wait_final(client, doc_id)["state"] == "accepted"
    assert client.get("/api/v1/documents", headers=ADMIN).json()["total"] == 1


def test_partner_profile_edit_and_fix_resend(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    # invoice with a missing buyer VAT -> DLQ, partner profile auto-created
    p = invoice_payload(odoo_id=1003)
    p["partner"] = {"odoo_id": 77, "name": "عميل ناقص", "vat": "", "type": "business", "country": "EG"}
    doc_id = client.post("/api/v1/documents", headers=key, json=p).json()["document_id"]
    assert wait_final(client, doc_id)["state"] == "dead_letter"
    partners = client.get(f"/api/v1/partners/{eg['id']}", headers=ADMIN).json()["items"]
    prof = next(x for x in partners if x["odoo_partner_id"] == 77)
    assert prof["issues"]  # flagged missing tax id
    # fix the profile
    r = client.put(f"/api/v1/partners/{eg['id']}/{prof['id']}", headers=ADMIN, json={"tax_id": "612345678"})
    assert r.status_code == 200 and r.json()["issues"] == []
    # fix-and-resend all DLQ docs for this partner
    r = client.post(f"/api/v1/partners/{eg['id']}/{prof['id']}/fix-resend", headers=ADMIN)
    assert r.status_code == 200 and r.json()["resent"] == 1
    assert wait_final(client, doc_id)["state"] == "accepted"


def test_partner_profile_backfills_future_documents(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    # first doc teaches the profile the partner's VAT
    p1 = invoice_payload(odoo_id=1006)
    p1["partner"] = {"odoo_id": 88, "name": "عميل متكرر", "vat": "455128901", "type": "business", "country": "EG"}
    d1 = client.post("/api/v1/documents", headers=key, json=p1).json()["document_id"]
    assert wait_final(client, d1)["state"] == "accepted"
    # a later doc for the same partner arrives without VAT -> backfilled from profile
    p2 = invoice_payload(odoo_id=1007)
    p2["partner"] = {"odoo_id": 88, "name": "عميل متكرر", "vat": "", "type": "business", "country": "EG"}
    d2 = client.post("/api/v1/documents", headers=key, json=p2).json()["document_id"]
    final = wait_final(client, d2)
    assert final["state"] == "accepted"
    assert final["partner_tax_id"] == "455128901"


def test_pdf_export(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    doc_id = client.post("/api/v1/documents", headers=key, json=invoice_payload(odoo_id=1004)).json()["document_id"]
    wait_final(client, doc_id)
    r = client.get(f"/api/v1/documents/{doc_id}/pdf", headers=ADMIN)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert len(r.content) > 5000
    assert "attachment" in r.headers["content-disposition"]


def test_batch_response_maps_documents(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    r = client.post("/api/v1/documents/batch", headers=key, json={
        "label": "map-test", "items": [invoice_payload(odoo_id=1008), invoice_payload(odoo_id=1009)]})
    assert r.status_code == 202
    body = r.json()
    assert body["count"] == 2
    assert {d["odoo_id"] for d in body["documents"]} == {1008, 1009}
    for d in body["documents"]:
        assert d["document_id"] and d["state"]  # workers may already be draining


def test_metrics_endpoint(client, eg):
    key = {"X-API-Key": eg["integration_key"]}
    doc_id = client.post("/api/v1/documents", headers=key, json=invoice_payload(odoo_id=1005)).json()["document_id"]
    wait_final(client, doc_id)
    r = client.get("/api/v1/metrics")
    assert r.status_code == 200
    assert "orchida_documents_total" in r.text
    assert 'state="accepted"' in r.text
    assert "orchida_queue_depth" in r.text
