"""Odoo tax category and refreshed resend regression coverage."""
import copy
import json
import time

import pytest
from fastapi.testclient import TestClient

from connector import orchestrator, validation
from connector.app import create_app
from connector.models import Company
from conftest import invoice_payload, make_settings

ADMIN = {"X-API-Key": "test-admin"}


def issue_codes(env, company_id, line):
    with env.sessions() as session:
        company = session.get(Company, company_id)
        canonical, _ = orchestrator.normalize(company, invoice_payload(lines=[line]))
        return {i.code for i in validation.validate_invoice(session, company, canonical)}


@pytest.mark.parametrize('category,rate,valid', [
    ('standard_vat', 14, True), ('standard_vat', 5, False),
    ('reduced_5', 5, True), ('reduced_5', 14, False),
    ('zero', 0, True), ('exempt', 0, True), ('non_taxable', 0, True),
    ('free_zone', 0, True), ('exempt', 5, False), ('zero', 14, False),
    ('service_charge', 12, True),
])
def test_egypt_tax_category_and_rate(env, company, category, rate, valid):
    line = {'name': 'Product', 'quantity': 1, 'unit_price': 100, 'tax': category, 'tax_rate': rate}
    assert ('eg_tax_category_rate' not in issue_codes(env, company['id'], line)) is valid


def test_egypt_unconfigured_odoo_tax_cannot_be_disabled(env, company):
    line = {'name': 'Product', 'quantity': 1, 'unit_price': 100, 'tax': 'zero',
            'tax_rate': 0, 'odoo_tax_category_missing': True}
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        c.validation_overrides = {'disabled_rules': ['odoo_tax_category_missing']}
        session.commit()
    assert 'odoo_tax_category_missing' in issue_codes(env, company['id'], line)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(make_settings(tmp_path))) as client:
        yield client


def wait_final(client, doc_id):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        d = client.get(f'/api/v1/documents/{doc_id}', headers=ADMIN).json()
        if d['state'] in ('accepted', 'dead_letter', 'rejected'):
            return d
        time.sleep(.08)
    pytest.fail('document did not reach a final state')


def test_resend_refresh_picks_up_category_and_retains_identity(client):
    company = client.post('/api/v1/companies', headers=ADMIN, json={
        'code': 'EG-ODOO-TAX', 'name': 'Company', 'country_code': 'EG',
        'tax_registration_number': '300125478912'}).json()
    key = {'X-API-Key': company['integration_key']}
    payload = invoice_payload(odoo_id=1023, lines=[{'name': 'Product', 'quantity': 1, 'unit_price': 100,
        'tax': 'standard_vat', 'tax_rate': 5, 'odoo_tax_category_missing': True}])
    doc_id = client.post('/api/v1/documents', headers=key, json=payload).json()['document_id']
    assert wait_final(client, doc_id)['state'] == 'dead_letter'
    fixed = copy.deepcopy(payload)
    fixed['lines'][0].update({'tax': 'reduced_5', 'odoo_tax_category_missing': False})
    # A different move, invoice number or document type cannot replace the snapshot.
    for field, value in [('odoo_id', 987), ('name', 'DIFFERENT'), ('move_type', 'out_refund'),
                         ('doc_type', 'credit_note')]:
        bad = copy.deepcopy(fixed)
        bad[field] = value
        response = client.post(f'/api/v1/documents/{doc_id}/resend', headers=key,
                               json={'refreshed_payload': bad})
        assert response.status_code == 409
        assert wait_final(client, doc_id)['state'] == 'dead_letter'
    response = client.post(f'/api/v1/documents/{doc_id}/resend', headers=key,
                           json={'refreshed_payload': fixed})
    assert response.status_code == 200
    doc = wait_final(client, doc_id)
    assert doc['state'] == 'accepted' and doc['id'] == doc_id and doc['amount_tax'] == 5
    archive = client.get(f'/api/v1/archives/{doc_id}', headers=ADMIN).json()
    item = json.loads(archive['content'])['invoiceLines'][0]['taxableItems'][0]
    assert item['taxType'] == 'T1' and item['subType'] == 'V010' and item['rate'] == 5
    assert client.get('/api/v1/documents', headers=ADMIN).json()['total'] == 1
    assert client.post(f'/api/v1/documents/{doc_id}/resend', headers=key,
                       json={'refreshed_payload': fixed}).status_code == 409


def test_resend_refresh_is_company_scoped(client):
    def provision(code):
        return client.post('/api/v1/companies', headers=ADMIN, json={
            'code': code, 'name': code, 'country_code': 'EG',
            'tax_registration_number': '300125478912'}).json()
    a, b = provision('EG-A'), provision('EG-B')
    payload = invoice_payload(odoo_id=1234)
    payload['partner']['vat'] = ''
    doc_id = client.post('/api/v1/documents', headers={'X-API-Key': a['integration_key']}, json=payload).json()['document_id']
    assert wait_final(client, doc_id)['state'] == 'dead_letter'
    response = client.post(f'/api/v1/documents/{doc_id}/resend', headers={'X-API-Key': b['integration_key']},
                           json={'refreshed_payload': payload})
    assert response.status_code == 403
    assert wait_final(client, doc_id)['state'] == 'dead_letter'


def test_ubl_tax_breakdown_groups_by_category_and_rate(env, company_ma):
    import xml.etree.ElementTree as ET
    from connector import adapters
    from connector.adapters.ubl import CBC, CAC

    payload = invoice_payload(currency='MAD', lines=[
        {'name': 'Standard', 'quantity': 1, 'unit_price': 100, 'tax': 'standard_vat', 'tax_rate': 20},
        {'name': 'Reduced', 'quantity': 1, 'unit_price': 200, 'tax': 'reduced_10', 'tax_rate': 10},
    ])
    payload['partner'] = {'name': 'Buyer', 'vat': '12345678', 'type': 'business', 'country': 'MA'}
    with env.sessions() as session:
        company = session.get(Company, company_ma['id'])
        canonical, _ = orchestrator.normalize(company, payload)
        assert not validation.validate_invoice(session, company, canonical)
        orchestrator.attach_mapped_codes(session, company, canonical)
        root = ET.fromstring(adapters.get(company.adapter_key).transform(canonical, company))
    subtotals = root.findall(f'{{{CAC}}}TaxTotal/{{{CAC}}}TaxSubtotal')
    actual = {(item.findtext(f'{{{CAC}}}TaxCategory/{{{CBC}}}ID'),
               item.findtext(f'{{{CAC}}}TaxCategory/{{{CBC}}}Percent')):
              (item.findtext(f'{{{CBC}}}TaxableAmount'), item.findtext(f'{{{CBC}}}TaxAmount'))
              for item in subtotals}
    assert actual == {('S', '20.00'): ('100.00', '20.00'), ('S', '10.00'): ('200.00', '20.00')}


def test_rejected_resend_keeps_previous_signed_archive(client):
    from sqlalchemy import select
    from connector.models import Archive
    company = client.post('/api/v1/companies', headers=ADMIN, json={
        'code': 'EG-ARCH', 'name': 'Company', 'country_code': 'EG',
        'tax_registration_number': '300125478912'}).json()
    key = {'X-API-Key': company['integration_key']}
    payload = invoice_payload(odoo_id=2024, simulate='rejected')
    doc_id = client.post('/api/v1/documents', headers=key, json=payload).json()['document_id']
    assert wait_final(client, doc_id)['state'] == 'rejected'
    fixed = copy.deepcopy(payload)
    fixed['lines'][0]['tax'] = 'reduced_5'
    fixed['lines'][0]['tax_rate'] = 5
    response = client.post(f'/api/v1/documents/{doc_id}/resend', headers=key,
                           json={'refreshed_payload': fixed})
    assert response.status_code == 200
    assert wait_final(client, doc_id)['state'] == 'accepted'
    current = json.loads(client.get(f'/api/v1/archives/{doc_id}', headers=ADMIN).json()['content'])
    assert current['invoiceLines'][0]['taxableItems'][0]['subType'] == 'V010'
    with client.app.state.sessions() as session:
        archives = session.scalars(select(Archive).where(Archive.document_id == doc_id)).all()
        assert len(archives) == 2  # the first signed submission remains retained
