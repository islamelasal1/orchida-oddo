"""Optional direct-to-Odoo webhook receiver.

The connector normally writes status back via JSON-RPC; deployments that
prefer push can point Orchida/connector webhooks at this endpoint instead.
HMAC-SHA256 verified with a timestamp window; duplicate/late status updates
are handled idempotently. A timestamp window alone does not prevent replays.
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
        if request.httprequest.content_length is not None and request.httprequest.content_length > 1024 * 1024:
            return request.make_json_response({"error": "body too large"}, status=413)
        # Odoo wraps Werkzeug's Request and exposes get_data, not stream.
        # Also enforce a size cap at the reverse proxy for chunked requests.
        request.httprequest.max_content_length = 1024 * 1024
        body = request.httprequest.get_data()
        if len(body) > 1024 * 1024:
            return request.make_json_response({"error": "body too large"}, status=413)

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
        except (ValueError, UnicodeDecodeError):
            return request.make_json_response({"error": "invalid JSON"}, status=400)
        if not isinstance(event, dict) or event.get("type") != "document.status":
            return request.make_json_response({"error": "unsupported event"}, status=400)
        submission = event.get("submission_uuid")
        status = event.get("status")
        if not isinstance(submission, str) or not submission.strip() or len(submission) > 64:
            return request.make_json_response({"error": "submission_uuid required"}, status=400)
        if status not in ("synced", "accepted", "rejected"):
            return request.make_json_response({"error": "invalid status"}, status=400)
        move = request.env["account.move"].sudo().search(
            [("orchida_submission_uuid", "=", submission), ("company_id", "=", company.id)], limit=1,
        )
        if not move:
            return request.make_json_response({"error": "submission not found"}, status=404)
        old = move.orchida_sync_state
        if old == status:
            return request.make_json_response({"ok": True, "duplicate": True})
        # Once final, late/out-of-order callbacks must not reverse the outcome.
        if old in ("accepted", "rejected", "dead_letter") or (old == "synced" and status == "synced"):
            return request.make_json_response({"ok": True, "ignored": True})
        vals = {"orchida_sync_state": status}
        if status == "rejected":
            vals["orchida_last_error"] = "%s: %s" % (event.get("code", ""), event.get("reason", ""))
        elif status == "accepted":
            vals["orchida_last_error"] = False
        move.write(vals)
        move._orchida_log("webhook_status", old, status, event, actor="orchida")
        move.message_post(body="Orchida: %s → %s" % (old, status))
        return request.make_json_response({"ok": True})
