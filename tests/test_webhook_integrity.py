"""Authenticated webhook identity, replay and transaction safety regressions."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from connector import webhooks
from connector.app import create_app
from connector.context import current_session
from connector.models import Company, Document, Job, SupplierWebhookReceipt
from connector.security import decrypt_text, verify_webhook_signature, webhook_signature
from conftest import drain_jobs, invoice_payload, make_settings
from test_inbound import supplier_event


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(make_settings(tmp_path))) as client:
        yield client


def provision(client, code):
    response = client.post('/api/v1/companies', headers={'X-API-Key': 'test-admin'}, json={
        'code': code, 'name': code, 'country_code': 'EG', 'tax_registration_number': '300125478912'})
    assert response.status_code == 201
    result = response.json()
    with client.app.state.sessions() as session:
        result['secret'] = decrypt_text(session.get(Company, result['id']).webhook_secret)
    return result


def send(client, company, event=None, body=None, timestamp=None):
    body = body if body is not None else json.dumps(event, ensure_ascii=False).encode()
    timestamp = timestamp or str(int(time.time()))
    return client.post('/api/v1/webhooks/orchida', content=body, headers={
        'X-Orchida-Company': company['code'], 'X-Orchida-Timestamp': timestamp,
        'X-Orchida-Signature': webhook_signature(company['secret'], timestamp, body)})


def test_supplier_redelivery_is_one_bill_even_with_new_timestamp_and_json_order(client):
    company = provision(client, 'EG-SUP')
    event = supplier_event(event_id='stable-event-1')
    first = send(client, company, event)
    assert first.status_code == 200 and first.json()['duplicate'] is False
    body = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    second = send(client, company, body=body, timestamp=str(int(time.time()) - 2))
    assert second.status_code == 200 and second.json()['duplicate'] is True
    assert second.json()['document_id'] == first.json()['document_id']
    with client.app.state.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Document).where(Document.direction == 'inbound')) == 1
        assert session.scalar(select(func.count()).select_from(SupplierWebhookReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(Job).where(Job.kind == 'inbound_bill')) == 1


def test_supplier_event_id_conflict_does_not_create_new_bill(client):
    company = provision(client, 'EG-CONFLICT')
    event = supplier_event(event_id='same-id')
    assert send(client, company, event).status_code == 200
    event['payload']['amount_total'] = 7000
    assert send(client, company, event).status_code == 409
    with client.app.state.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Document).where(Document.direction == 'inbound')) == 1


def test_supplier_event_id_scoped_by_company(client):
    a, b = provision(client, 'EG-A'), provision(client, 'EG-B')
    event = supplier_event(event_id='same-event')
    first, second = send(client, a, event), send(client, b, event)
    assert first.status_code == second.status_code == 200
    assert first.json()['document_id'] != second.json()['document_id']


def test_supplier_without_event_id_deduplicates_canonical_payload(client):
    company = provision(client, 'EG-COMPAT')
    event = supplier_event()
    first = send(client, company, event)
    second = send(client, company, event)
    assert first.status_code == second.status_code == 200
    assert second.json()['duplicate'] and first.json()['document_id'] == second.json()['document_id']
    event['payload']['name'] = 'another invoice'
    assert send(client, company, event).json()['duplicate'] is False


@pytest.mark.parametrize('event', [None, [], 'hello', {'type': []}, {'type': 'supplier_invoice'},
    {'type': 'supplier_invoice', 'event_id': [], 'payload': {'name': 'N', 'partner': {}, 'lines': []}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [None]}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [], 'amount_total': 'bad'}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N' * 81, 'partner': {}, 'lines': []}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {'name': []}, 'lines': []}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [], 'currency': {}}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [], 'issue_date': '2024-99-99'}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [{'quantity': 'bad'}]}},
    {'type': 'supplier_invoice', 'payload': {'name': 'N', 'partner': {}, 'lines': [{'tax_code': []}]}},
    {'type': 'document.status', 'status': 'accepted'},
    {'type': 'document.status', 'status': 'accepted', 'submission_uuid': ''},
    {'type': 'document.status', 'status': [], 'submission_uuid': 'x'},
])
def test_signed_invalid_events_are_rejected_without_500(client, event):
    company = provision(client, 'EG-BAD')
    assert send(client, company, event).status_code == 400


def test_signed_bad_encoding_nan_and_oversize_rejected(client):
    company = provision(client, 'EG-BYTES')
    assert send(client, company, body=b'\xff').status_code == 400
    assert send(client, company, body=b'{"type":"alert","x":NaN}').status_code == 400
    assert send(client, company, body=b' ' * (1024 * 1024 + 1)).status_code == 413


def test_invalid_signature_formats_do_not_raise():
    ts = str(int(time.time()))
    for signature in ['', '🙂' * 64, 'z' * 64, None, 23]:
        assert not verify_webhook_signature('secret', ts, b'{}', signature)
    assert not verify_webhook_signature('', ts, b'{}', webhook_signature('', ts, b'{}'))


def test_context_is_restored_for_success_and_error(env, company):
    assert current_session.get() is None
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        secret = decrypt_text(c.webhook_secret)
        body, ts = b'{"type":"alert"}', str(int(time.time()))
        webhooks.process_delivery(session, env.ctx, c, body, webhook_signature(secret, ts, body), ts)
        assert current_session.get() is None
        with pytest.raises(webhooks.WebhookError):
            webhooks.process_delivery(session, env.ctx, c, b'[]', webhook_signature(secret, ts, b'[]'), ts)
        assert current_session.get() is None
        session.rollback()


def test_supplier_receipt_rolls_back_with_failed_transaction(env, company, monkeypatch):
    import connector.orchestrator as orch
    def fail(*args, **kwargs):
        raise RuntimeError('injected failure')
    monkeypatch.setattr(orch, 'create_inbound', fail)
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        with pytest.raises(RuntimeError):
            webhooks.apply_event(session, env.ctx, c, supplier_event(event_id='rollback'))
        session.rollback()
    with env.sessions() as session:
        assert session.scalar(select(func.count()).select_from(SupplierWebhookReceipt)) == 0
        assert session.scalar(select(func.count()).select_from(Document)) == 0


def test_concurrent_supplier_redeliveries_are_idempotent(client):
    company = provision(client, 'EG-RACE')
    event = supplier_event(event_id='race-1')
    barrier = threading.Barrier(2)
    def one():
        barrier.wait()
        return send(client, company, event)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = list(pool.map(lambda _: one(), range(2)))
    assert a.status_code == b.status_code == 200
    assert a.json()['document_id'] == b.json()['document_id']
    assert sorted([a.json()['duplicate'], b.json()['duplicate']]) == [False, True]
    with client.app.state.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Document).where(Document.direction == 'inbound')) == 1


def test_inbound_resend_is_explicitly_rejected(client):
    company = provision(client, 'EG-INBOUND')
    event = supplier_event(event_id='empty-lines')
    event['payload']['lines'] = []
    result = send(client, company, event).json()
    doc_id = result['document_id']
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        doc = client.get(f'/api/v1/documents/{doc_id}', headers={'X-API-Key': 'test-admin'}).json()
        if doc['state'] == 'dead_letter':
            break
        time.sleep(.05)
    assert doc['state'] == 'dead_letter'
    response = client.post(f'/api/v1/documents/{doc_id}/resend', headers={'X-API-Key': 'test-admin'}, json={})
    assert response.status_code == 409
    assert 'Inbound supplier bill resend is not supported' in response.json()['detail']
    assert client.get(f'/api/v1/documents/{doc_id}', headers={'X-API-Key': 'test-admin'}).json()['state'] == 'dead_letter'


def test_partner_bulk_resend_excludes_inbound_bills(client):
    company = provision(client, 'EG-PARTNER')
    outbound = invoice_payload(odoo_id=404)
    outbound['partner'] = {'name': 'Same Partner', 'vat': '', 'type': 'business', 'country': 'EG', 'odoo_id': 77}
    oid = client.post('/api/v1/documents', headers={'X-API-Key': company['integration_key']}, json=outbound).json()['document_id']
    inbound = supplier_event(event_id='inbound-match')
    inbound['payload']['partner'] = {'name': 'Same Partner', 'vat': ''}
    inbound['payload']['lines'] = []
    iid = send(client, company, inbound).json()['document_id']
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        docs = [client.get(f'/api/v1/documents/{id}', headers={'X-API-Key': 'test-admin'}).json() for id in (oid, iid)]
        if all(d['state'] == 'dead_letter' for d in docs):
            break
        time.sleep(.05)
    assert [d['state'] for d in docs] == ['dead_letter', 'dead_letter']
    profiles = client.get(f"/api/v1/partners/{company['id']}", headers={'X-API-Key': 'test-admin'}).json()['items']
    profile = next(p for p in profiles if p['odoo_partner_id'] == 77)
    client.put(f"/api/v1/partners/{company['id']}/{profile['id']}", headers={'X-API-Key': 'test-admin'}, json={'tax_id': '455128901'})
    response = client.post(f"/api/v1/partners/{company['id']}/{profile['id']}/fix-resend", headers={'X-API-Key': 'test-admin'})
    assert response.status_code == 200 and response.json()['document_ids'] == [oid]
    assert client.get(f'/api/v1/documents/{iid}', headers={'X-API-Key': 'test-admin'}).json()['state'] == 'dead_letter'
