import base64
import json
import logging

from odoo import _, fields, models
from odoo.exceptions import UserError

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
    # Connector transport (delegates to the company-level client)
    # ------------------------------------------------------------------
    def _orchida_request(self, method, path, payload=None, raw=False):
        self.ensure_one()
        company = self.company_id
        if not (company.orchida_enabled and company.orchida_base_url and company.orchida_api_key):
            return None
        return company._orchida_request(method, path, payload=payload, raw=raw)

    def _orchida_payload(self):
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        lines = []
        # Odoo 17 marks product lines display_type='product' (older versions: False).
        # Keep only real product lines; skip tax / payment_term / section / note lines.
        for line in self.invoice_line_ids.filtered(lambda l: l.display_type in ("product", False)):
            tax = line.tax_ids[:1]
            # A zero-percent tax is not enough to distinguish export, exemption,
            # free zone or out-of-scope. Require the explicit category in Egypt.
            category = tax.orchida_tax_category if tax else False
            # Unknown company country must not silently guess an Egyptian tax
            # subtype either; configure the company country and tax category.
            egypt = (self.company_id.country_id.code or "") in ("", "EG")
            lines.append({
                "name": line.name or "",
                "product_code": line.product_id.default_code or "",
                "uom": line.product_uom_id.name or "Units",
                "quantity": line.quantity,
                "unit_price": line.price_unit,
                "discount_pct": line.discount,
                "tax": category or ("standard_vat" if tax and tax.amount > 0 else "zero"),
                "tax_rate": tax.amount if tax and tax.amount_type == "percent" else None,
                "odoo_tax_category_missing": bool(egypt and not category),
                # Never silently flatten multiple, fixed, grouped, price-included
                # or withholding taxes into a single percentage on a net price.
                "unsupported_odoo_tax": len(line.tax_ids) > 1 or bool(
                    tax and (tax.amount_type != "percent" or tax.amount < 0 or tax.price_include)
                ),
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
                # Refresh the snapshot so changes to Odoo tax configuration are
                # picked up rather than replaying the stale rejected payload.
                result = move._orchida_request("POST", f"/api/v1/documents/{move.orchida_document_id}/resend",
                                               {"refreshed_payload": move._orchida_payload()})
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

    # ------------------------------------------------------------------
    # Fix & resend wizard (spec: selective resend with accountant corrections)
    # ------------------------------------------------------------------
    def action_orchida_fix_resend(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Orchida — Fix & Resend"),
            "res_model": "orchida.resend.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_move_id": self.id},
        }

    # ------------------------------------------------------------------
    # Printable PDF from the connector, attached to the invoice
    # ------------------------------------------------------------------
    def action_orchida_download_pdf(self):
        self.ensure_one()
        if not self.orchida_document_id:
            raise UserError(_("This invoice has not been submitted to Orchida yet."))
        try:
            content = self._orchida_request("GET", f"/api/v1/documents/{self.orchida_document_id}/pdf", raw=True)
        except Exception as exc:  # noqa: BLE001
            raise UserError(_("Could not fetch the Orchida PDF: %s") % exc) from exc
        name = "orchida_%s.pdf" % (self.name or self.id).replace("/", "_")
        attachment = self.env["ir.attachment"].sudo().create({
            "name": name,
            "type": "binary",
            "datas": base64.b64encode(content),
            "res_model": "account.move",
            "res_id": self.id,
            "mimetype": "application/pdf",
        })
        self._orchida_log("pdf_downloaded", detail={"attachment_id": attachment.id}, actor=self.env.user.login)
        self.message_post(body=_("Orchida tax-invoice PDF attached."), attachment_ids=[attachment.id])
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment.id}?download=true",
            "target": "self",
        }

    # ------------------------------------------------------------------
    # Batch submission from the invoice list (spec: month-end batch pressure)
    # ------------------------------------------------------------------
    def action_orchida_batch_send(self):
        moves = self.filtered(lambda m: m.move_type in ("out_invoice", "out_refund") and m.state == "posted")
        if not moves:
            raise UserError(_("Select posted customer invoices / credit notes."))
        companies = moves.company_id
        if len(companies) != 1:
            raise UserError(_("Batch submission works on one company at a time."))
        company = companies
        result = company._orchida_request("POST", "/api/v1/documents/batch",
                                          {"label": "Odoo batch %s" % fields.Datetime.now(),
                                           "items": [m._orchida_payload() for m in moves]})
        docs = {d.get("odoo_id"): d for d in (result or {}).get("documents", [])}
        for move in moves:
            d = docs.get(move.id) or {}
            move.write({
                "orchida_sync_state": d.get("state", "queued"),
                "orchida_document_id": d.get("document_id") or move.orchida_document_id,
                "orchida_last_error": False,
            })
            move._orchida_log("batch_submitted", None, d.get("state", "queued"),
                              {"batch_id": (result or {}).get("batch_id")}, actor=self.env.user.login)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Orchida batch"),
                "message": _("%s documents queued (batch %s).") % (len(moves), (result or {}).get("batch_id", "")[:8]),
                "type": "success",
            },
        }

    # ------------------------------------------------------------------
    # In-app alerting: schedule an activity when a document is rejected/DLQ
    # (spec: multi-channel notifications — in-app on rejection)
    # ------------------------------------------------------------------
    def write(self, vals):
        res = super().write(vals)
        if "orchida_sync_state" in vals and vals["orchida_sync_state"] in ("rejected", "dead_letter"):
            activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
            for move in self:
                if not activity_type:
                    break
                existing = move.activity_ids.filtered(
                    lambda a: a.activity_type_id == activity_type and "Orchida" in (a.summary or ""))
                if existing:
                    continue
                move.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=move.invoice_user_id.id or self.env.user.id,
                    summary=_("Orchida: invoice %s") % vals["orchida_sync_state"],
                    note=_("The tax authority rejected this invoice or it is held in the dead-letter queue. "
                           "Open the Orchida tab, fix the data and use Fix & Resend.<br/>%s") % (move.orchida_last_error or ""),
                )
        return res
