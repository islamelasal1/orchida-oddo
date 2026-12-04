"""Odoo integration client.

Production: JSON-RPC (external API) — writes sync status back onto account.move
(custom fields added by the Odoo addon) and creates draft vendor bills for the
inbound path. Demo: an in-process simulated ERP (mock_odoo_moves table) so the
full bi-directional flow can be exercised without a live Odoo instance.
"""
from __future__ import annotations

import logging
from typing import Protocol

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from .models import MockOdooMove

log = logging.getLogger("orchida.odoo")


class OdooClient(Protocol):
    def update_move_state(self, company, odoo_id: int | None, state: str, submission_uuid: str | None = None, error: str | None = None) -> None: ...

    def create_draft_vendor_bill(self, company, bill: dict) -> int: ...


class SimulatedOdoo:
    """Demo mirror of Odoo account.move.

    Uses the pipeline's shared session when inside a worker/webhook run
    (context.current_session), otherwise opens its own.
    """

    def __init__(self, sessions: sessionmaker):
        self.sessions = sessions

    def _session(self):
        from .context import current_session

        s = current_session.get()
        return s, s is None  # (session, owns_session)

    def update_move_state(self, company, odoo_id, state, submission_uuid=None, error=None) -> None:
        if odoo_id is None:
            return
        s, owns = self._session()
        if owns:
            s = self.sessions()
        try:
            move = s.scalar(
                select(MockOdooMove).where(MockOdooMove.company_id == company.id, MockOdooMove.odoo_id == odoo_id)
            )
            if move is not None:
                move.orchida_state = state
                if submission_uuid:
                    move.submission_uuid = submission_uuid
            if owns:
                s.commit()
        finally:
            if owns:
                s.close()

    def create_draft_vendor_bill(self, company, bill: dict) -> int:
        s, owns = self._session()
        if owns:
            s = self.sessions()
        try:
            next_id = 90000 + (s.scalar(select(func.count(MockOdooMove.id))) or 0) + 1
            move = MockOdooMove(
                company_id=company.id,
                odoo_id=next_id,
                move_type="in_invoice",
                name=bill.get("ref") or bill.get("name", "BILL"),
                partner=bill.get("partner", {}).get("name", ""),
                amount_total=bill.get("amount_total", 0),
                currency=bill.get("currency", company.currency),
                state="draft",
                orchida_state="bill_created",
            )
            s.add(move)
            if owns:
                s.commit()
            else:
                s.flush()
            return next_id
        finally:
            if owns:
                s.close()


class RoutingOdooClient:
    """Per-company routing: JSON-RPC when odoo_url is configured, the
    simulator in demo mode, otherwise a logged no-op (write-back skipped)."""

    def __init__(self, sim: "SimulatedOdoo", rpc: "JsonRpcOdooClient", demo: bool):
        self.sim, self.rpc, self.demo = sim, rpc, demo

    def _target(self, company):
        if company.odoo_url:
            return self.rpc
        if self.demo:
            return self.sim
        return None

    def update_move_state(self, company, odoo_id, state, submission_uuid=None, error=None) -> None:
        t = self._target(company)
        if t is None:
            log.debug("No Odoo connection for %s — skipping write-back", company.code)
            return
        t.update_move_state(company, odoo_id, state, submission_uuid, error)

    def create_draft_vendor_bill(self, company, bill: dict) -> int:
        t = self._target(company)
        if t is None:
            raise RuntimeError(f"No Odoo connection configured for company {company.code}")
        return t.create_draft_vendor_bill(company, bill)


class JsonRpcOdooClient:
    """Real Odoo external API client (used when company.odoo_url is set)."""

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout
        self._uid_cache: dict[int, int] = {}

    def _call(self, company, service: str, method: str, args: list):
        from .security import decrypt_text

        payload = {"jsonrpc": "2.0", "method": "call", "id": 1, "params": {"service": service, "method": method, "args": args}}
        r = httpx.post(f"{company.odoo_url.rstrip('/')}/jsonrpc", json=payload, timeout=self.timeout)
        r.raise_for_status()
        data = r.json()
        if data.get("error"):
            raise RuntimeError(f"Odoo RPC error: {data['error']}")
        return data.get("result")

    def _uid(self, company) -> int:
        from .security import decrypt_text

        if company.id not in self._uid_cache:
            api_key = decrypt_text(company.odoo_api_key_encrypted) if company.odoo_api_key_encrypted else ""
            uid = self._call(company, "common", "authenticate", [company.odoo_db, company.odoo_user, api_key, {}])
            if not uid:
                raise RuntimeError("Odoo authentication failed")
            self._uid_cache[company.id] = uid
        return self._uid_cache[company.id]

    def _execute(self, company, model: str, method: str, *args, **kwargs):
        from .security import decrypt_text

        api_key = decrypt_text(company.odoo_api_key_encrypted) if company.odoo_api_key_encrypted else ""
        # execute_kw signature: (db, uid, password, model, method, args_list, kwargs_dict).
        # Method keyword args (e.g. search_read's fields=/limit=) MUST go in the trailing
        # kwargs dict — passing them positionally makes Odoo treat the dict as a domain
        # field and raise "Invalid field 'fields'". Verified against a real Odoo 17 server.
        return self._call(
            company, "object", "execute_kw",
            [company.odoo_db, self._uid(company), api_key, model, method, list(args), kwargs],
        )

    def update_move_state(self, company, odoo_id, state, submission_uuid=None, error=None) -> None:
        if odoo_id is None:
            return
        vals: dict = {"orchida_sync_state": state}
        if submission_uuid:
            vals["orchida_submission_uuid"] = submission_uuid
        vals["orchida_last_error"] = error or False
        try:
            self._execute(company, "account.move", "write", [odoo_id], vals)
        except Exception:  # noqa: BLE001 — status write-back must never break the pipeline
            log.exception("Failed to write sync state back to Odoo move %s", odoo_id)

    @staticmethod
    def _unwrap_id(result):
        """Odoo 17 create() returns a list of ids ([6]); older versions return an int.
        Normalise to a single int so it can be used as res_id / many2one value."""
        if isinstance(result, (list, tuple)):
            return result[0] if result else None
        return result

    def create_draft_vendor_bill(self, company, bill: dict) -> int:
        partner = bill.get("partner", {})
        partner_id = None
        if partner.get("vat"):
            found = self._execute(company, "res.partner", "search_read", [["vat", "=", partner["vat"]]], fields=["id"], limit=1)
            if found:
                partner_id = found[0]["id"]
        if partner_id is None:
            partner_id = self._unwrap_id(self._execute(company, "res.partner", "create", [{"name": partner.get("name", "Supplier"), "vat": partner.get("vat", False), "supplier_rank": 1}]))
        lines = [
            (0, 0, {
                "name": l.get("name", ""),
                "quantity": l.get("quantity", 1),
                "price_unit": l.get("unit_price", 0),
                "discount": l.get("discount_pct", 0),
            })
            for l in bill.get("lines", [])
        ]
        move_id = self._unwrap_id(self._execute(company, "account.move", "create", [{
            "move_type": "in_invoice",
            "partner_id": partner_id,
            "invoice_date": bill.get("issue_date"),
            "ref": bill.get("name", ""),
            "invoice_line_ids": lines,
        }]))
        # Archive the original supplier document on the bill (legal retention).
        try:
            import base64
            import json as _json

            self._execute(company, "ir.attachment", "create", [{
                "name": "orchida_supplier_%s.json" % (bill.get("name") or move_id),
                "type": "binary",
                "datas": base64.b64encode(_json.dumps(bill, ensure_ascii=False).encode()).decode(),
                "res_model": "account.move",
                "res_id": move_id,
                "mimetype": "application/json",
            }])
        except Exception:  # noqa: BLE001 — attachment is best-effort, bill creation must stand
            log.warning("Could not attach original supplier document to bill %s", move_id, exc_info=True)
        return move_id
