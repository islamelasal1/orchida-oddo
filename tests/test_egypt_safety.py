"""Regression tests for Egyptian e-invoice identity and tax safety."""
import json

import pytest
from sqlalchemy import select

from connector import adapters, mapping, orchestrator, validation
from connector.models import Archive, AuditEvent, Company, Document
from connector.security import decrypt_text
from conftest import drain_jobs, invoice_payload


def codes(env, company_id, payload):
    with env.sessions() as session:
        company = session.get(Company, company_id)
        canonical, _ = orchestrator.normalize(company, payload)
        return {i.code for i in validation.validate_invoice(session, company, canonical)}


@pytest.mark.parametrize('total,missing', [(24999.99, False), (25000, True), (25000.01, True)])
def test_egypt_individual_threshold_boundary(env, company, total, missing):
    payload = invoice_payload(amount_total=total)
    payload['partner'] = {'name': 'Individual', 'vat': '', 'type': 'person', 'country': 'EG'}
    assert ('buyer_tax_id_missing' in codes(env, company['id'], payload)) is missing


@pytest.mark.parametrize('identifier,valid', [('29801011234567', True), ('123456789', False),
                                               ('2980101123456A', False), ('', True)])
def test_egypt_individual_national_id_format(env, company, identifier, valid):
    payload = invoice_payload()
    payload['partner'] = {'name': 'Individual', 'vat': identifier, 'type': 'person', 'country': 'EG'}
    assert ('buyer_tax_id_format' not in codes(env, company['id'], payload)) is valid


def test_existing_explicit_threshold_is_preserved(env, company):
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        c.validation_overrides = {'buyer_tax_threshold': 500}
        session.commit()
    payload = invoice_payload()
    payload['partner'] = {'name': 'Individual', 'vat': '', 'type': 'person', 'country': 'EG'}
    assert 'buyer_tax_id_missing' in codes(env, company['id'], payload)


@pytest.mark.parametrize('key,code,subtype', [
    ('entertainment', 'T7', 'Ent01'), ('resource_fee', 'T8', 'RD01'),
    ('service_charge', 'T9', 'SC01'), ('municipality_fee', 'T10', 'Mn01'),
])
def test_sector_percentage_subtypes_in_envelope(env, company, key, code, subtype):
    payload = invoice_payload(lines=[{'name': 'Service', 'quantity': 1, 'unit_price': 100,
                                      'tax': key, 'tax_rate': 12}])
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        canonical, _ = orchestrator.normalize(c, payload)
        assert not validation.validate_invoice(session, c, canonical)
        orchestrator.attach_mapped_codes(session, c, canonical)
        item = json.loads(adapters.get(c.adapter_key).transform(canonical, c))['invoiceLines'][0]['taxableItems'][0]
    assert (item['taxType'], item['subType'], item['amount']) == (code, subtype, 12)


@pytest.mark.parametrize('key', ['table_fixed', 'withholding', 'stamp_fixed'])
def test_unsupported_egypt_taxes_go_to_dlq_even_if_disabled(env, company, key):
    payload = invoice_payload(lines=[{'name': 'Service', 'quantity': 1, 'unit_price': 100, 'tax': key}])
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        c.validation_overrides = {'disabled_rules': ['unsupported_tax_calculation']}
        doc = orchestrator.create_outbound(session, env.ctx, c, payload)
        doc_id = doc.id
        session.commit()
    drain_jobs(env)
    with env.sessions() as session:
        doc = session.get(Document, doc_id)
        assert doc.state == 'dead_letter' and doc.submission_uuid is None
        assert session.scalar(select(Archive).where(Archive.document_id == doc_id)) is None
        event = session.scalar(select(AuditEvent).where(AuditEvent.document_id == doc_id,
                                                        AuditEvent.action == 'validation_failed'))
        assert 'unsupported_tax_calculation' in {i['code'] for i in event.detail['issues']}


def test_multiple_odoo_taxes_blocked_even_when_totals_appear_valid(env, company):
    payload = invoice_payload(lines=[{'name': 'Service', 'quantity': 1, 'unit_price': 100,
                                      'tax': 'standard_vat', 'unsupported_odoo_tax': True}])
    assert 'unsupported_tax_calculation' in codes(env, company['id'], payload)


def test_egp_person_id_is_sent_to_eta_receiver(env, company):
    payload = invoice_payload()
    payload['partner'] = {'name': 'Individual', 'vat': '29801011234567', 'type': 'person', 'country': 'EG'}
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        doc = orchestrator.create_outbound(session, env.ctx, c, payload)
        doc_id = doc.id
        session.commit()
    drain_jobs(env)
    with env.sessions() as session:
        assert session.get(Document, doc_id).state == 'accepted'
        archive = session.scalar(select(Archive).where(Archive.document_id == doc_id))
        receiver = json.loads(decrypt_text(archive.content_encrypted))['receiver']
        assert receiver['type'] == 'P' and receiver['id'] == '29801011234567'


@pytest.mark.parametrize('key', ['table_percentage', 'entertainment', 'resource_fee', 'service_charge', 'municipality_fee'])
def test_variable_egypt_tax_rate_must_be_explicit(env, company, key):
    payload = invoice_payload(lines=[{'name': 'Service', 'quantity': 1, 'unit_price': 100, 'tax': key}])
    assert 'tax_rate_required' in codes(env, company['id'], payload)
    payload['lines'][0]['tax_rate'] = 0
    assert 'tax_rate_required' not in codes(env, company['id'], payload)


@pytest.mark.parametrize('rate', [-1, 1000, 'invalid', 'nan', 'inf', True])
def test_invalid_tax_rate_is_non_disableable(env, company, rate):
    payload = invoice_payload(lines=[{'name': 'Service', 'quantity': 1, 'unit_price': 100,
                                      'tax': 'standard_vat', 'tax_rate': rate}])
    with env.sessions() as session:
        c = session.get(Company, company['id'])
        c.validation_overrides = {'disabled_rules': ['invalid_tax_rate', 'tax_rate_required']}
        session.commit()
    assert 'invalid_tax_rate' in codes(env, company['id'], payload)
