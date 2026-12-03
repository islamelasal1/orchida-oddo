"""Optional direct-to-Odoo webhook receiver.

The connector normally writes status back via JSON-RPC; deployments that
prefer push can point Orchida/connector webhooks at this endpoint instead.
HMAC-SHA256 verified, replay-protected, idempotent.
"""
import hashlib
import hmac
import json
import logging
import time

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class OrchidaWebhookController(http.Controller):

    @http.route("/orchida/webhook", type="http", auth="public", methods=["POST"], csrf=False)
    def orchida_webhook(self, **kwargs):
        company_code = request.httprequest.headers.get("X-Orchida-Company", "")
        timestamp = request.httprequest.headers.get("X-Orchida-Timestamp", "")
        signature = request.httprequest.headers.get("X-Orchida-Signature", "")
        body = request.httprequest.get_data()

        company = request.env["res.company"].sudo().search([("orchida_company_code", "=", company_code)], limit=1)
        if not company or not company.orchida_webhook_secret:
            return request.make_json_response({"error": "unknown company"}, status=401)
        try:
            if abs(time.time() - int(timestamp)) > 300:
                raise ValueError("stale timestamp")
            expected = hmac.new(
                company.orchida_webhook_secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(expected, signature):
                raise ValueError("bad signature")
        except (ValueError, TypeError):
            return request.make_json_response({"error": "invalid signature"}, status=401)

        try:
            event = json.loads(body)
        except json.JSONDecodeError:
            return request.make_json_response({"error": "invalid JSON"}, status=400)

        if event.get("type") == "document.status":
            move = request.env["account.move"].sudo().search(
                [("orchida_submission_uuid", "=", event.get("submission_uuid")), ("company_id", "=", company.id)],
                limit=1,
            )
            if move:
                old = move.orchida_sync_state
                vals = {"orchida_sync_state": event.get("status", old)}
                if event.get("status") == "rejected":
                    vals["orchida_last_error"] = "%s: %s" % (event.get("code", ""), event.get("reason", ""))
                move.write(vals)
                move._orchida_log("webhook_status", old, event.get("status"), event, actor="orchida")
                move.message_post(body="Orchida: %s → %s" % (old, event.get("status")))
        return request.make_json_response({"ok": True})
