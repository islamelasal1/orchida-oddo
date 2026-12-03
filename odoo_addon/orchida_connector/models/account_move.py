import json
import logging

import requests

from odoo import _, fields, models

_logger = logging.getLogger(__name__)

SYNC_STATES = [
    ("not_sent", "Not Sent"),
    ("posted", "Posted in Odoo"),
    ("queued", "Queued"),
    ("preparing", "Preparing"),
    ("signed", "Digitally Signed"),
    ("submitted", "Sent to Portal"),
    ("synced", "Synced"),
    ("accepted", "Accepted"),
    ("rejected", "Rejected"),
    ("retrying", "Retrying"),
    ("dead_letter", "Dead Letter (DLQ)"),
    ("connection_error", "Connector Unreachable"),
]


class AccountMove(models.Model):
    _inherit = "account.move"

    orchida_sync_state = fields.Selection(
        SYNC_STATES, string="Orchida Sync State", default="not_sent", copy=False, tracking=True, index=True,
    )
    orchida_document_id = fields.Char(string="Orchida Document ID", copy=False)
    orchida_submission_uuid = fields.Char(string="Orchida Submission UUID", copy=False, index=True)
    orchida_last_error = fields.Text(string="Orchida Last Error", copy=False)
    orchida_payment_method = fields.Selection(
        [("cash", "Cash"), ("credit", "Credit"), ("bank_transfer", "Bank Transfer"),
         ("card", "Card"), ("cheque", "Cheque")],
        string="e-Invoice Payment Method", default="credit", copy=True,
    )

    # ------------------------------------------------------------------
    # Connector transport
    # ------------------------------------------------------------------
    def _orchida_request(self, method, path, payload=None):
        self.ensure_one()
        company = self.company_id
        if not (company.orchida_enabled and company.orchida_base_url and company.orchida_api_key):
            return None
        url = company.orchida_base_url.rstrip("/") + path
        resp = requests.request(
            method, url,
            headers={"X-API-Key": company.orchida_api_key, "Content-Type": "application/json"},
            data=json.dumps(payload) if payload is not None else None,
            timeout=8,
        )
        resp.raise_for_status()
        return resp.json() if resp.content else {}

    def _orchida_payload(self):
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        lines = []
        for line in self.invoice_line_ids.filtered(lambda l: not l.display_type):
            tax = line.tax_ids[:1]
            lines.append({
                "name": line.name or "",
                "product_code": line.product_id.default_code or "",
                "uom": line.product_uom_id.name or "Units",
                "quantity": line.quantity,
                "unit_price": line.price_unit,
                "discount_pct": line.discount,
                "tax": "standard_vat" if tax and tax.amount > 0 else "zero",
            })
        return {
            "odoo_id": self.id,
            "move_type": self.move_type,
            "name": self.name,
            "invoice_date": fields.Date.to_string(self.invoice_date or self.date),
            "due_date": fields.Date.to_string(self.invoice_date_due) if self.invoice_date_due else "",
            "currency": self.currency_id.name,
            "payment_method": self.orchida_payment_method or "credit",
            "partner": {
                "odoo_id": partner.id,
                "name": partner.name or "",
                "vat": partner.vat or "",
                "type": "business" if partner.company_type == "company" else "person",
                "country": partner.country_id.code or self.company_id.country_id.code or "",
                "address": " ".join(filter(None, [partner.street, partner.city])),
            },
            "lines": lines,
            "amount_untaxed": self.amount_untaxed,
            "amount_tax": self.amount_tax,
            "amount_total": self.amount_total,
        }

    def _orchida_log(self, event_type, from_state=None, to_state=None, detail=None, actor="odoo"):
        self.env["orchida.sync.log"].sudo().create({
            "move_id": self.id,
            "company_id": self.company_id.id,
            "direction": "outbound" if self.move_type in ("out_invoice", "out_refund") else "inbound",
            "event_type": event_type,
            "from_state": from_state,
            "to_state": to_state,
            "detail": json.dumps(detail, ensure_ascii=False) if detail else False,
            "actor": actor,
        })

    # ------------------------------------------------------------------
    # Automatic submission on posting (never blocks the posting itself)
    # ------------------------------------------------------------------
    def action_post(self):
        res = super().action_post()
        for move in self.filtered(
            lambda m: m.move_type in ("out_invoice", "out_refund")
            and m.company_id.orchida_enabled and m.state == "posted"
        ):
            move._orchida_submit()
        return res

    def _orchida_submit(self):
        self.ensure_one()
        old = self.orchida_sync_state
        try:
            result = self._orchida_request("POST", "/api/v1/documents", self._orchida_payload())
            if result:
                self.write({
                    "orchida_sync_state": result.get("state", "queued"),
                    "orchida_document_id": result.get("document_id"),
                    "orchida_last_error": False,
                })
                self._orchida_log("submitted_to_connector", old, result.get("state"), result)
                self.message_post(body=_("Sent to Orchida connector for e-invoicing (queued)."))
        except Exception as exc:  # noqa: BLE001 — posting must never fail because of the connector
            _logger.warning("Orchida connector unreachable for move %s: %s", self.id, exc)
            self.write({"orchida_sync_state": "connection_error", "orchida_last_error": str(exc)})
            self._orchida_log("connection_error", old, "connection_error", {"error": str(exc)})
            self.message_post(body=_("Orchida connector unreachable — the invoice is posted and will need a manual resend. %s") % exc)

    def action_orchida_resend(self):
        for move in self:
            if not move.orchida_document_id:
                move._orchida_submit()
                continue
            try:
                result = move._orchida_request("POST", f"/api/v1/documents/{move.orchida_document_id}/resend", {})
                move.write({"orchida_sync_state": (result or {}).get("state", "queued"), "orchida_last_error": False})
                move._orchida_log("selective_resend", None, "queued", result, actor=self.env.user.login)
                move.message_post(body=_("Selective resend requested via Orchida connector."))
            except Exception as exc:  # noqa: BLE001
                move.orchida_last_error = str(exc)
                move.message_post(body=_("Orchida resend failed: %s") % exc)
        return True

    def action_open_orchida_dashboard(self):
        self.ensure_one()
        url = self.company_id.orchida_dashboard_url or "https://connector.orchidatax.com"
        return {"type": "ir.actions.act_url", "url": url, "target": "new"}
