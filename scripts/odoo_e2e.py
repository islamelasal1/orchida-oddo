#!/usr/bin/env python3
"""End-to-end verification against a REAL Odoo 17 server (not a mock).

This closes the connector's biggest declared limit: it drives a live Odoo 17
instance through the three production flows and asserts the round-trip:

  1. OUTBOUND  — post a customer invoice in Odoo → the addon auto-submits to the
                 connector → the (simulated) authority accepts → the signed PDF
                 is fetched back and attached to the invoice inside Odoo.
  2. WEBHOOK   — a signed HMAC status webhook updates the move's sync state in
                 Odoo; a bad signature is rejected (401); a rejection schedules
                 an in-app activity on the invoice.
  3. VENDOR    — an inbound supplier bill is created as a draft ``in_invoice`` in
                 Odoo via JSON-RPC, the partner is created/reused by VAT, the
                 original JSON is attached, and sync state is written back.

Prerequisites (see docs/ARCHITECTURE.md → "Real Odoo 17 E2E"):
  * A running Odoo 17 with the ``orchida_connector`` addon installed.
  * A running connector (``ORCHIDA_DEMO=1`` autopilot is fine) reachable from Odoo.
  * An EG company integration key (rotate via POST /companies/{id}/rotate-key).

Usage:
  python3 scripts/odoo_e2e.py \
      --odoo-url http://127.0.0.1:8069 --db odoo17 --user admin --password admin \
      --connector-url http://127.0.0.1:8000 --admin-key orchida-admin-demo \
      --eg-key orch_xxx --company-code ORCH-EG

Exit code 0 = all three flows PASS; non-zero = a flow failed (message printed).
The script is idempotent: it reuses accounts/journals/taxes/partners by natural
keys so it can be re-run against the same database.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import xmlrpc.client
from types import SimpleNamespace

import httpx

# Make the connector package importable when run as `python3 scripts/odoo_e2e.py`.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Odoo:
    """Thin XML-RPC helper that mirrors Odoo 17's execute_kw conventions."""

    def __init__(self, url: str, db: str, user: str, password: str):
        self.url, self.db, self.user, self.password = url.rstrip("/"), db, user, password
        common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self.uid = common.authenticate(db, user, password, {})
        if not self.uid:
            raise SystemExit("Odoo authentication failed — check db/user/password")
        self.models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")

    def ex(self, model, method, *args, **kw):
        # Method kwargs (fields=/limit=) MUST be real kwargs, never positional.
        return self.models.execute_kw(self.db, self.uid, self.password, model, method, list(args), kw)

    def create(self, model, vals):
        r = self.ex(model, "create", vals)
        return r[0] if isinstance(r, list) else r  # Odoo 17 returns [id]

    def one(self, model, domain, fields=("id",)):
        r = self.ex(model, "search_read", domain, fields=list(fields), limit=1)
        return r[0] if r else None

    def ensure(self, model, domain, vals):
        rec = self.one(model, domain)
        return rec["id"] if rec else self.create(model, vals)


def setup_accounting(o: Odoo) -> dict:
    """Minimal chart of accounts + journals + 14% tax (Odoo prerequisite, not addon logic)."""
    eg = o.one("res.country", [["code", "=", "EG"]])
    cid = eg["id"] if eg else False
    o.ex("res.company", "write", [1], {"country_id": cid, "account_fiscal_country_id": cid})
    egp = o.one("res.currency", [["name", "=", "EGP"], ["active", "in", [True, False]]])
    egp_id = egp["id"] if egp else o.create("res.currency", {"name": "EGP", "symbol": "E£", "rounding": 0.01, "active": True})
    o.ex("res.currency", "write", [egp_id], {"active": True})

    def acc(code, name, atype, reconcile=False):
        return o.ensure("account.account", [["code", "=", code], ["company_id", "=", 1]],
                        {"code": code, "name": name, "account_type": atype, "reconcile": reconcile, "company_id": 1})

    recv = acc("110010", "Receivable", "asset_receivable", True)
    pay = acc("210010", "Payable", "liability_payable", True)
    income = acc("400010", "Product Sales", "income")
    expense = acc("600010", "Expenses", "expense")
    taxacc = acc("220010", "VAT Received", "liability_current")
    sale_j = o.ensure("account.journal", [["code", "=", "EGP"]],
                      {"name": "E-Invoices EGP", "type": "sale", "code": "EGP", "currency_id": egp_id})
    pur_j = o.one("account.journal", [["type", "=", "purchase"]])
    if not pur_j:
        o.create("account.journal", {"name": "Vendor Bills", "type": "purchase", "code": "BILL", "default_account_id": expense})
    tg = o.ensure("account.tax.group", [["name", "=", "VAT E2E"]], {"name": "VAT E2E", "country_id": cid})
    tax = o.ensure("account.tax", [["name", "=", "VAT 14%"]],
                   {"name": "VAT 14%", "amount": 14, "amount_type": "percent", "type_tax_use": "sale", "tax_group_id": tg, "country_id": cid})
    # An explicit legal category is required for Egyptian Odoo taxes.
    o.ex("account.tax", "write", [tax], {"orchida_tax_category": "standard_vat"})
    tobj = o.ex("account.tax", "read", [tax], fields=["invoice_repartition_line_ids"])[0]
    for rl in o.ex("account.tax.repartition.line", "read", tobj["invoice_repartition_line_ids"], fields=["id", "repartition_type"]):
        if rl["repartition_type"] == "tax":
            o.ex("account.tax.repartition.line", "write", [rl["id"]], {"account_id": taxacc})
    return {"cid": cid, "egp": egp_id, "recv": recv, "pay": pay, "income": income, "sale_j": sale_j, "tax": tax}


def flow_outbound(o: Odoo, ctx: dict, args) -> tuple[int, str, str]:
    partner = o.create("res.partner", {"name": "عميل E2E الحقيقي", "vat": "455128901", "company_type": "company",
                                       "country_id": ctx["cid"], "street": "القاهرة", "customer_rank": 1,
                                       "property_account_receivable_id": ctx["recv"], "property_account_payable_id": ctx["pay"]})
    move = o.create("account.move", {"move_type": "out_invoice", "partner_id": partner, "invoice_date": "2026-12-03",
                                     "journal_id": ctx["sale_j"], "currency_id": ctx["egp"], "orchida_payment_method": "credit",
                                     "invoice_line_ids": [(0, 0, {"name": "جهاز نقاط بيع Orchida POS-X", "quantity": 2, "price_unit": 1000.0,
                                                                  "account_id": ctx["income"], "tax_ids": [(6, 0, [ctx["tax"]])]})]})
    o.ex("account.move", "action_post", [move])
    time.sleep(1)
    m = o.ex("account.move", "read", [move], fields=["name", "state", "orchida_sync_state", "orchida_document_id", "amount_total"])[0]
    print("  after post:", {k: m[k] for k in ("name", "state", "orchida_sync_state", "orchida_document_id", "amount_total")})
    assert m["state"] == "posted" and m["orchida_document_id"], "addon did not submit on post"
    doc_id = m["orchida_document_id"]

    c = httpx.Client(base_url=args.connector_url, timeout=20)
    A = {"X-API-Key": args.admin_key}
    final = None
    for _ in range(80):
        d = c.get(f"/api/v1/documents/{doc_id}", headers=A).json()
        if d["state"] in ("accepted", "rejected", "dead_letter"):
            final = d
            break
        time.sleep(0.3)
    assert final, "connector never reached a terminal state"
    print("  connector:", final["name"], final["state"], "total:", final["amount_total"], "ref:", final.get("authority_ref"))
    assert final["state"] == "accepted" and final["odoo_id"] == move, f"unexpected connector state: {final['state']} / {final.get('last_error')}"

    o.ex("account.move", "action_orchida_download_pdf", [move])
    atts = o.ex("ir.attachment", "search_read",
                [["res_model", "=", "account.move"], ["res_id", "=", move], ["name", "like", "orchida_"]],
                fields=["name", "mimetype"])
    assert any(a["mimetype"] == "application/pdf" for a in atts), "PDF not attached back in Odoo"
    print("  PDF attached:", [a["name"] for a in atts])
    return move, doc_id, final.get("submission_uuid") or ""


def flow_webhook(o: Odoo, move: int, submission: str, args) -> None:
    secret = args.webhook_secret
    o.ex("account.move", "write", [move], {"orchida_submission_uuid": submission or "e2e-sub"})
    event = {"type": "document.status", "submission_uuid": submission or "e2e-sub", "status": "accepted", "authority_ref": "EG-E2E"}
    body = json.dumps(event).encode()
    ts = str(int(time.time()))
    sig = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    url = f"{args.odoo_url.rstrip('/')}/orchida/webhook"
    hdr = {"X-Orchida-Company": args.company_code, "X-Orchida-Timestamp": ts, "Content-Type": "application/json"}
    r = httpx.post(url, content=body, headers={**hdr, "X-Orchida-Signature": sig})
    assert r.status_code == 200, f"signed webhook rejected: {r.status_code} {r.text}"
    st = o.ex("account.move", "read", [move], fields=["orchida_sync_state"])[0]["orchida_sync_state"]
    assert st == "accepted", f"webhook did not update state (got {st})"
    bad = httpx.post(url, content=body, headers={**hdr, "X-Orchida-Signature": "bad"})
    assert bad.status_code == 401, f"bad signature not rejected (got {bad.status_code})"
    replay = httpx.post(url, content=body, headers={**hdr, "X-Orchida-Signature": sig})
    assert replay.status_code == 200 and replay.json().get("duplicate"), "replay was not idempotent"
    late = {**event, "status": "rejected", "reason": "late"}
    late_body = json.dumps(late).encode()
    late_sig = hmac.new(secret.encode(), ts.encode() + b"." + late_body, hashlib.sha256).hexdigest()
    late_res = httpx.post(url, content=late_body, headers={**hdr, "X-Orchida-Signature": late_sig})
    assert late_res.status_code == 200 and late_res.json().get("ignored"), "late callback not ignored"
    missing = json.dumps({"type": "document.status", "status": "accepted"}).encode()
    missing_sig = hmac.new(secret.encode(), ts.encode() + b"." + missing, hashlib.sha256).hexdigest()
    missing_res = httpx.post(url, content=missing, headers={**hdr, "X-Orchida-Signature": missing_sig})
    assert missing_res.status_code == 400, "missing submission accepted"
    assert o.ex("account.move", "read", [move], fields=["orchida_sync_state"])[0]["orchida_sync_state"] == "accepted"
    o.ex("account.move", "write", [move], {"orchida_sync_state": "rejected", "orchida_last_error": "ETA-BR-0142: e2e"})
    acts = o.ex("mail.activity", "search_read", [["res_model", "=", "account.move"], ["res_id", "=", move]], fields=["summary"])
    assert any("Orchida" in (a["summary"] or "") for a in acts), "no rejection activity scheduled"
    print("  signed webhook → accepted; bad signature → 401; rejection → activity ✓")


def flow_vendor_bill(args) -> None:
    from cryptography.fernet import Fernet
    from connector.security import init_crypto, encrypt_text
    from connector.odoo_client import JsonRpcOdooClient

    init_crypto(Fernet.generate_key())
    company = SimpleNamespace(id=999, odoo_url=args.odoo_url, odoo_db=args.db, odoo_user=args.user,
                              odoo_api_key_encrypted=encrypt_text(args.password))
    vat = str(700000000 + int(time.time()) % 1000000)  # unique per run → exercises create path
    bill = {"partner": {"vat": vat, "name": "مورّد E2E", "type": "business"}, "issue_date": "2026-12-03",
            "currency": "EGP", "name": f"SUP/E2E/{vat[-4:]}",
            "lines": [{"name": "خدمات استضافة", "quantity": 1, "unit_price": 5000, "tax": "standard_vat"}]}
    client = JsonRpcOdooClient()
    move_id = client.create_draft_vendor_bill(company, bill)
    assert isinstance(move_id, int), f"create() id not unwrapped: {move_id!r}"

    o = Odoo(args.odoo_url, args.db, args.user, args.password)
    mv = o.ex("account.move", "read", [move_id], fields=["move_type", "state", "ref", "partner_id"])[0]
    assert mv["move_type"] == "in_invoice" and mv["state"] == "draft" and mv["ref"] == bill["name"], mv
    pid = mv["partner_id"][0]
    pr = o.ex("res.partner", "read", [pid], fields=["vat", "supplier_rank"])[0]
    assert pr["vat"] == vat and pr["supplier_rank"] >= 1, pr
    atts = o.ex("ir.attachment", "search_read", [["res_model", "=", "account.move"], ["res_id", "=", move_id]], fields=["name"])
    assert any("orchida_supplier" in a["name"] for a in atts), atts
    mv2 = client.create_draft_vendor_bill(company, dict(bill, name=bill["name"] + "B"))
    p2 = o.ex("account.move", "read", [mv2], fields=["partner_id"])[0]["partner_id"][0]
    assert p2 == pid, "partner not reused by VAT"
    client.update_move_state(company, move_id, "accepted", submission_uuid=f"EG-IN-{vat[-4:]}")
    st = o.ex("account.move", "read", [move_id], fields=["orchida_sync_state"])[0]["orchida_sync_state"]
    assert st == "accepted", st
    print(f"  draft bill {move_id} + partner {pid} (created/reused by VAT) + JSON attachment + write-back ✓")


def main() -> int:
    p = argparse.ArgumentParser(description="Real Odoo 17 end-to-end verification")
    p.add_argument("--odoo-url", default="http://127.0.0.1:8069")
    p.add_argument("--db", default="odoo17")
    p.add_argument("--user", default="admin")
    p.add_argument("--password", default="admin")
    p.add_argument("--connector-url", default="http://127.0.0.1:8000")
    p.add_argument("--admin-key", default="orchida-admin-demo")
    p.add_argument("--eg-key", required=True, help="EG company integration key")
    p.add_argument("--company-code", default="ORCH-EG")
    p.add_argument("--webhook-secret", default="e2e-webhook-secret-123")
    args = p.parse_args()

    o = Odoo(args.odoo_url, args.db, args.user, args.password)
    print(f"Connected to Odoo (uid={o.uid})")
    o.ex("res.company", "write", [1], {"orchida_enabled": True, "orchida_base_url": args.connector_url,
                                       "orchida_api_key": args.eg_key, "orchida_company_code": args.company_code,
                                       "orchida_webhook_secret": args.webhook_secret})
    ctx = setup_accounting(o)
    print("Accounting prerequisites ready ✓\n")

    print("[1/3] OUTBOUND invoice → connector → accepted → PDF back in Odoo")
    move, doc_id, submission = flow_outbound(o, ctx, args)
    print("  PASS ✓\n")

    print("[2/3] INBOUND signed webhook → Odoo state + HMAC guard + rejection activity")
    flow_webhook(o, move, submission, args)
    print("  PASS ✓\n")

    print("[3/3] INBOUND vendor bill → real Odoo draft + partner-by-VAT + attachment + write-back")
    flow_vendor_bill(args)
    print("  PASS ✓\n")

    print("ALL THREE REAL-ODOO-17 E2E FLOWS PASSED ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
