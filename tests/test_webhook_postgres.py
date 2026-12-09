"""Optional isolated PostgreSQL integration test. Set ORCHIDA_TEST_POSTGRES_URL.

The database must be dedicated to this test; migrations/tables will be created.
"""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from connector.app import create_app
from connector.models import Company, Document, Job, SupplierWebhookReceipt
from connector.security import decrypt_text, webhook_signature
from conftest import make_settings
from test_inbound import supplier_event


@pytest.mark.skipif(not os.environ.get('ORCHIDA_TEST_POSTGRES_URL'), reason='requires isolated PostgreSQL test database')
def test_postgres_concurrent_supplier_receipts(tmp_path):
    settings = make_settings(tmp_path, database_url=os.environ['ORCHIDA_TEST_POSTGRES_URL'])
    with TestClient(create_app(settings)) as client:
        company = client.post('/api/v1/companies', headers={'X-API-Key': 'test-admin'}, json={
            'code': 'PG-SUP', 'name': 'Postgres Test', 'country_code': 'EG',
            'tax_registration_number': '300125478912'}).json()
        with client.app.state.sessions() as session:
            secret = decrypt_text(session.get(Company, company['id']).webhook_secret)
        event = supplier_event(event_id='pg-race')
        body, ts = json.dumps(event).encode(), str(int(time.time()))
        headers = {'X-Orchida-Company': company['code'], 'X-Orchida-Timestamp': ts,
                   'X-Orchida-Signature': webhook_signature(secret, ts, body)}
        barrier = threading.Barrier(4)
        def send(_):
            barrier.wait()
            return client.post('/api/v1/webhooks/orchida', headers=headers, content=body)
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(send, range(4)))
        assert all(r.status_code == 200 for r in responses)
        assert len({r.json()['document_id'] for r in responses}) == 1
        assert sum(not r.json()['duplicate'] for r in responses) == 1
        with client.app.state.sessions() as session:
            assert session.scalar(select(func.count()).select_from(Document).where(Document.direction == 'inbound')) == 1
            assert session.scalar(select(func.count()).select_from(SupplierWebhookReceipt)) == 1
            assert session.scalar(select(func.count()).select_from(Job).where(Job.kind == 'inbound_bill')) == 1
