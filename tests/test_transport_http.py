"""Production-transport contract tests against a real local HTTP server.

Closes the gap between the demo simulator and the production clients:
* HttpOrchidaClient — OAuth2 client-credentials, token caching, transient vs
  permanent failure mapping, submission contract.
* JsonRpcOdooClient — authenticate → execute_kw, status write-back, draft vendor
  bill creation incl. partner matching and original-document attachment.
"""
import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from connector.models import Company
from connector.odoo_client import JsonRpcOdooClient
from connector.orchida_client import HttpOrchidaClient
from connector.retry import PermanentError, TransientError
from connector.security import encrypt_text


class Gateway(BaseHTTPRequestHandler):
    """Minimal Orchida gateway + Odoo JSON-RPC in one server."""

    server_version = "ContractTest/1.0"

    def log_message(self, *a):  # silence
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        st = self.server.state
        if self.path == "/oauth/token":
            st["token_calls"] += 1
            form = dict(p.split("=", 1) for p in raw.decode().split("&"))
            st["last_grant"] = form
            if st.get("bad_credentials"):
                return self._json(401, {"error": "invalid_client"})
            return self._json(200, {"access_token": f"tok-{st['token_calls']}", "expires_in": 3600})
        if self.path == "/api/v1/documents":
            st["submissions"].append({
                "auth": self.headers.get("Authorization"),
                "company": self.headers.get("X-Orchida-Company"),
                "body": json.loads(raw),
            })
            if st.get("submit_status", 200) != 200:
                code = st["submit_status"]
                st["submit_status"] = 200  # one-shot failure
                return self._json(code, {"error": "boom"})
            return self._json(200, {"submission_uuid": "sub-0001"})
        if self.path == "/jsonrpc":
            req = json.loads(raw)
            params = req["params"]
            service, method, args = params["service"], params["method"], params["args"]
            st["rpc_calls"].append((service, method, args))
            if service == "common" and method == "authenticate":
                return self._json(200, {"jsonrpc": "2.0", "id": req["id"], "result": 7})
            if service == "object" and method == "execute_kw":
                # Real Odoo execute_kw carries a trailing kwargs dict (7 elements).
                _db, _uid, _key, model, meth, margs, mkwargs = args
                if model == "res.partner" and meth == "search_read":
                    # fields=/limit= must arrive as kwargs, never inside the domain.
                    assert mkwargs.get("fields") == ["id"] and mkwargs.get("limit") == 1
                    return self._json(200, {"result": [{"id": 42}] if st.get("partner_exists") else []})
                if model == "res.partner" and meth == "create":
                    return self._json(200, {"result": [43]})  # Odoo 17 create returns a list
                if model == "account.move" and meth == "create":
                    return self._json(200, {"result": [9001]})
                if model == "account.move" and meth == "write":
                    return self._json(200, {"result": True})
                if model == "ir.attachment" and meth == "create":
                    # res_id must be an int, never the raw [id] list from create().
                    assert isinstance(margs[0][0].get("res_id"), int)
                    return self._json(200, {"result": [555]})
            return self._json(200, {"result": None})
        return self._json(404, {"error": "not found"})


@pytest.fixture
def gateway():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    srv.state = {"token_calls": 0, "submissions": [], "rpc_calls": [], "partner_exists": True}
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown()


@pytest.fixture
def prod_company(env, company, gateway):
    with env.sessions() as s:
        c = s.get(Company, company["id"])
        c.orchida_client_id = "client-abc"
        c.orchida_client_secret_encrypted = encrypt_text("secret-xyz")
        c.odoo_url = f"http://127.0.0.1:{gateway.server_address[1]}"
        c.odoo_db = "proddb"
        c.odoo_user = "bot@company.com"
        c.odoo_api_key_encrypted = encrypt_text("odoo-api-key")
        s.commit()
        return c.id


def _company(env, cid):
    with env.sessions() as s:
        return s.get(Company, cid)


def test_oauth2_client_credentials_and_token_cache(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = HttpOrchidaClient(f"http://127.0.0.1:{gateway.server_address[1]}")
    r1 = client.submit(c, "<xml/>", "ubl_xml", {})
    r2 = client.submit(c, "<xml/>", "ubl_xml", {})
    assert r1.submission_uuid == "sub-0001" and r2.submission_uuid == "sub-0001"
    st = gateway.state
    assert st["token_calls"] == 1  # cached across submissions
    grant = st["last_grant"]
    assert grant["grant_type"] == "client_credentials"
    assert grant["client_id"] == "client-abc" and grant["client_secret"] == "secret-xyz"
    sub = st["submissions"][0]
    assert sub["auth"] == "Bearer tok-1"
    assert sub["company"] == c.code
    assert sub["body"]["format"] == "ubl_xml" and sub["body"]["document"] == "<xml/>"


def test_http_transient_503_then_success(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = HttpOrchidaClient(f"http://127.0.0.1:{gateway.server_address[1]}")
    gateway.state["submit_status"] = 503
    with pytest.raises(TransientError):
        client.submit(c, "{}", "json", {})
    assert client.submit(c, "{}", "json", {}).submission_uuid == "sub-0001"


def test_http_permanent_400(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = HttpOrchidaClient(f"http://127.0.0.1:{gateway.server_address[1]}")
    gateway.state["submit_status"] = 400
    with pytest.raises(PermanentError):
        client.submit(c, "{}", "json", {})


def test_http_bad_credentials_permanent(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = HttpOrchidaClient(f"http://127.0.0.1:{gateway.server_address[1]}")
    gateway.state["bad_credentials"] = True
    with pytest.raises(PermanentError):
        client.submit(c, "{}", "json", {})


def test_http_unreachable_transient(env, prod_company):
    c = _company(env, prod_company)
    client = HttpOrchidaClient("http://127.0.0.1:1", timeout=0.5)  # nothing listens on port 1
    with pytest.raises(TransientError):
        client.submit(c, "{}", "json", {})


def test_jsonrpc_status_writeback(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = JsonRpcOdooClient()
    client.update_move_state(c, 123, "accepted", submission_uuid="uuid-9")
    calls = gateway.state["rpc_calls"]
    auth = next(x for x in calls if x[1] == "authenticate")
    assert auth[2][0] == "proddb" and auth[2][1] == "bot@company.com" and auth[2][2] == "odoo-api-key"
    write = next(x for x in calls if x[1] == "execute_kw" and x[2][3] == "account.move" and x[2][4] == "write")
    assert write[2][5] == [[123], {"orchida_sync_state": "accepted", "orchida_submission_uuid": "uuid-9", "orchida_last_error": False}]
    # uid cached: a second write-back must not re-authenticate
    client.update_move_state(c, 124, "rejected", error="ETA-BR-0142")
    assert sum(1 for x in gateway.state["rpc_calls"] if x[1] == "authenticate") == 1


def test_jsonrpc_vendor_bill_with_existing_partner_and_attachment(env, gateway, prod_company):
    c = _company(env, prod_company)
    client = JsonRpcOdooClient()
    bill = {"name": "SUP/77", "issue_date": "2026-12-01",
            "partner": {"name": "مورد", "vat": "455128901"},
            "lines": [{"name": "بند", "quantity": 2, "unit_price": 100, "discount_pct": 0}]}
    move_id = client.create_draft_vendor_bill(c, bill)
    assert move_id == 9001
    calls = gateway.state["rpc_calls"]
    search = next(x for x in calls if x[2][3] == "res.partner" and x[2][4] == "search_read")
    assert search[2][5][0] == [["vat", "=", "455128901"]]
    # Regression: fields/limit must be kwargs (element 6), not a positional domain dict.
    assert search[2][6] == {"fields": ["id"], "limit": 1}
    create = next(x for x in calls if x[2][3] == "account.move" and x[2][4] == "create")
    vals = create[2][5][0][0]
    assert vals["move_type"] == "in_invoice" and vals["partner_id"] == 42 and vals["ref"] == "SUP/77"
    att = next(x for x in calls if x[2][3] == "ir.attachment" and x[2][4] == "create")
    avals = att[2][5][0][0]
    assert avals["res_model"] == "account.move" and avals["res_id"] == 9001
    assert json.loads(base64.b64decode(avals["datas"]))["name"] == "SUP/77"


def test_jsonrpc_vendor_bill_creates_unknown_partner(env, gateway, prod_company):
    gateway.state["partner_exists"] = False
    c = _company(env, prod_company)
    client = JsonRpcOdooClient()
    bill = {"name": "SUP/78", "issue_date": "2026-12-01",
            "partner": {"name": "مورد جديد", "vat": "999888777"},
            "lines": [{"name": "بند", "quantity": 1, "unit_price": 50}]}
    assert client.create_draft_vendor_bill(c, bill) == 9001
    calls = gateway.state["rpc_calls"]
    pcreate = next(x for x in calls if x[2][3] == "res.partner" and x[2][4] == "create")
    assert pcreate[2][5][0][0]["vat"] == "999888777" and pcreate[2][5][0][0]["supplier_rank"] == 1
    create = next(x for x in calls if x[2][3] == "account.move" and x[2][4] == "create")
    assert create[2][5][0][0]["partner_id"] == 43
