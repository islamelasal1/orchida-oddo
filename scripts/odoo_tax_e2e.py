#!/usr/bin/env python3
"""Exercise Egyptian Odoo tax classification against a disposable Odoo 17 database.

Requires the addon upgraded, demo connector on :8000, and an already enabled
Odoo company with a working integration key (scripts/odoo_e2e.py configures it).
Creates test taxes and posted invoices; do not use with a production database.
Authority acceptance is simulated, not ETA clearance.
"""
from __future__ import annotations

import argparse
import json
import time
import uuid

import httpx

from odoo_e2e import Odoo, setup_accounting


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--odoo-url', default='http://127.0.0.1:8069')
    parser.add_argument('--db', default='odoo17')
    parser.add_argument('--user', default='admin')
    parser.add_argument('--password', default='admin')
    parser.add_argument('--connector-url', default='http://127.0.0.1:8000')
    parser.add_argument('--admin-key', default='orchida-admin-demo')
    args = parser.parse_args()
    o = Odoo(args.odoo_url, args.db, args.user, args.password)
    ctx = setup_accounting(o)
    api = httpx.Client(base_url=args.connector_url, headers={'X-API-Key': args.admin_key}, timeout=20)
    suffix = uuid.uuid4().hex[:8]
    group = o.one('account.tax.group', [['name', '=', 'VAT E2E']])['id']
    tax_account = o.one('account.account', [['code', '=', '220010'], ['company_id', '=', 1]])['id']
    partner = o.create('res.partner', {'name': f'Tax E2E {suffix}', 'vat': '455128901', 'company_type': 'company',
        'country_id': ctx['cid'], 'property_account_receivable_id': ctx['recv'],
        'property_account_payable_id': ctx['pay']})

    def new_tax(label, rate, category=None, included=False):
        vals = {'name': f'Orchida {label} {suffix}', 'amount': rate, 'amount_type': 'percent',
                'type_tax_use': 'sale', 'tax_group_id': group, 'country_id': ctx['cid'],
                'price_include': included}
        if category:
            vals['orchida_tax_category'] = category
        tax = o.create('account.tax', vals)
        line_ids = o.ex('account.tax', 'read', [tax], fields=['invoice_repartition_line_ids'])[0]['invoice_repartition_line_ids']
        for line in o.ex('account.tax.repartition.line', 'read', line_ids, fields=['id', 'repartition_type']):
            if line['repartition_type'] == 'tax':
                o.ex('account.tax.repartition.line', 'write', [line['id']], {'account_id': tax_account})
        return tax

    def post(tax):
        move = o.create('account.move', {'move_type': 'out_invoice', 'partner_id': partner,
            'invoice_date': '2026-12-03', 'journal_id': ctx['sale_j'], 'currency_id': ctx['egp'],
            'invoice_line_ids': [(0, 0, {'name': f'Tax test {suffix}', 'quantity': 1, 'price_unit': 1000,
                'account_id': ctx['income'], 'tax_ids': [(6, 0, [tax])]})]})
        o.ex('account.move', 'action_post', [move])
        data = o.ex('account.move', 'read', [move], fields=['orchida_document_id', 'orchida_sync_state'])[0]
        assert data['orchida_document_id'], f"Odoo failed to submit: {data}"
        return move, data['orchida_document_id']

    def final(doc_id):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            response = api.get(f'/api/v1/documents/{doc_id}')
            response.raise_for_status()
            doc = response.json()
            if doc['state'] in ('accepted', 'rejected', 'dead_letter'):
                return doc
            time.sleep(.2)
        raise AssertionError(f'document did not finish: {doc_id}')

    # No category: even though the total fits, never classify 5% as standard VAT.
    tax5 = new_tax('5% unconfigured', 5)
    move, doc_id = post(tax5)
    held = final(doc_id)
    assert held['state'] == 'dead_letter', held
    issue_codes = {i['code'] for e in held['events'] if e['action'] == 'validation_failed'
                   for i in (e['detail'] or {}).get('issues', [])}
    assert 'odoo_tax_category_missing' in issue_codes, issue_codes
    o.ex('account.tax', 'write', [tax5], {'orchida_tax_category': 'reduced_5'})
    o.ex('account.move', 'action_orchida_resend', [move])
    fixed = final(doc_id)
    assert fixed['state'] == 'accepted', fixed
    archive = api.get(f'/api/v1/archives/{doc_id}').json()
    item = json.loads(archive['content'])['invoiceLines'][0]['taxableItems'][0]
    assert (item['taxType'], item['subType'], item['rate'], item['amount']) == ('T1', 'V010', 5, 50), item
    print('Unconfigured 5% held; configured reduced_5 and resent same document: T1/V010/5% ✓')

    for category, subtype in [('zero', 'V001'), ('exempt', 'V003'), ('non_taxable', 'V004'), ('free_zone', 'V002')]:
        _, doc_id = post(new_tax(category, 0, category))
        doc = final(doc_id)
        assert doc['state'] == 'accepted', doc
        item = json.loads(api.get(f'/api/v1/archives/{doc_id}').json()['content'])['invoiceLines'][0]['taxableItems'][0]
        assert item['subType'] == subtype and item['rate'] == 0, item
        print(f'{category}: {subtype} ✓')

    _, doc_id = post(new_tax('included 14%', 14, 'standard_vat', included=True))
    held = final(doc_id)
    assert held['state'] == 'dead_letter', held
    issue_codes = {i['code'] for e in held['events'] if e['action'] == 'validation_failed'
                   for i in (e['detail'] or {}).get('issues', [])}
    assert 'unsupported_tax_calculation' in issue_codes, issue_codes
    print('Price-included tax held instead of incorrectly calculated ✓')
    print('REAL ODOO TAX TESTS PASSED (simulated authority)')


if __name__ == '__main__':
    main()
