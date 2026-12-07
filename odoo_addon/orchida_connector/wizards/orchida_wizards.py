"""Accountant-facing wizards: everything happens inside Odoo (spec: 100%).

* Fix & Resend       — correct a rejected invoice (buyer VAT / payment method)
                       and selectively resend it without duplicating records.
* Partner tax profile — push a corrected customer tax profile to the connector
                       and resend every DLQ document of that partner (figure 3).
* Tax report         — download the authority-aligned period report (CSV/JSON).
"""
import base64
import json
import logging

from odoo import _, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class OrchidaResendWizard(models.TransientModel):
    _name = "orchida.resend.wizard"
    _description = "Orchida Fix & Resend"

    move_id = fields.Many2one("account.move", required=True, ondelete="cascade")
    partner_vat = fields.Char(string="Corrected buyer tax ID")
    payment_method = fields.Selection(
        [("cash", "Cash"), ("credit", "Credit"), ("bank_transfer", "Bank Transfer"),
         ("card", "Card"), ("cheque", "Cheque")],
        string="Corrected payment method",
    )

    def action_apply(self):
        self.ensure_one()
        move = self.move_id
        corrections = {}
        if self.partner_vat:
            corrections["partner_vat"] = self.partner_vat.strip()
        if self.payment_method:
            corrections["payment_method"] = self.payment_method
        if not corrections:
            raise UserError(_("Enter at least one correction (tax ID or payment method)."))
        try:
            if not move.orchida_document_id:
                # Never reached the connector: fix locally then submit fresh.
                if self.partner_vat:
                    move.partner_id.commercial_partner_id.vat = self.partner_vat.strip()
                if self.payment_method:
                    move.orchida_payment_method = self.payment_method
                move._orchida_submit()
            else:
                result = move._orchida_request(
                    "POST", f"/api/v1/documents/{move.orchida_document_id}/resend",
                    {"corrections": corrections, "refreshed_payload": move._orchida_payload()},
                )
                move.write({"orchida_sync_state": (result or {}).get("state", "queued"),
                            "orchida_last_error": False})
                move._orchida_log("selective_resend", None, "queued", corrections, actor=self.env.user.login)
                if self.partner_vat:
                    move.partner_id.commercial_partner_id.vat = self.partner_vat.strip()
                if self.payment_method:
                    move.orchida_payment_method = self.payment_method
                move.message_post(body=_("Orchida fix & resend requested: %s") % json.dumps(corrections, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            raise UserError(_("Orchida resend failed: %s") % exc) from exc
        return {"type": "ir.actions.act_window_close"}


class OrchidaPartnerWizard(models.TransientModel):
    _name = "orchida.partner.wizard"
    _description = "Orchida Partner Tax Profile — Fix & Resend"

    partner_id = fields.Many2one("res.partner", required=True, ondelete="cascade")
    tax_id = fields.Char(string="Tax registration number", required=True)
    buyer_type = fields.Selection(
        [("business", "Business"), ("person", "Individual"), ("foreign", "Foreign")],
        string="Buyer type", default="business", required=True,
    )
    resend_dlq = fields.Boolean(string="Resend this partner's rejected/DLQ documents", default=True)

    def action_apply(self):
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        company = self.env.company
        partner.vat = self.tax_id.strip()
        try:
            cid = company._orchida_connector_company_id()
            profiles = company._orchida_request("GET", f"/api/v1/partners/{cid}") or {}
            profile = next((p for p in profiles.get("items", [])
                            if p.get("odoo_partner_id") == partner.id), None)
            if profile is None:
                raise UserError(_("This partner has no profile on the connector yet — post one invoice first."))
            company._orchida_request("PUT", f"/api/v1/partners/{cid}/{profile['id']}",
                                     {"tax_id": self.tax_id.strip(), "buyer_type": self.buyer_type})
            resent = 0
            if self.resend_dlq:
                result = company._orchida_request("POST", f"/api/v1/partners/{cid}/{profile['id']}/fix-resend")
                resent = (result or {}).get("resent", 0)
        except UserError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise UserError(_("Orchida profile update failed: %s") % exc) from exc
        partner.message_post(body=_("Orchida tax profile updated (VAT %s); %s held documents resent.")
                             % (self.tax_id, resent))
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"title": _("Orchida"), "type": "success",
                       "message": _("Profile saved; %s documents resent.") % resent},
        }


class OrchidaTaxReportWizard(models.TransientModel):
    _name = "orchida.tax.report.wizard"
    _description = "Orchida Tax Report Download"

    date_from = fields.Date(required=True, default=lambda self: fields.Date.today().replace(day=1))
    date_to = fields.Date(required=True, default=fields.Date.today)
    report_format = fields.Selection([("csv", "CSV (Excel)"), ("json", "JSON")],
                                     default="csv", required=True, string="Format")

    def action_download(self):
        self.ensure_one()
        company = self.env.company
        path = (f"/api/v1/reports/tax?date_from={self.date_from}&date_to={self.date_to}"
                f"&format={self.report_format}")
        try:
            cid = company._orchida_connector_company_id()
            content = company._orchida_request("GET", path + f"&company_id={cid}", raw=True)
        except Exception as exc:  # noqa: BLE001
            raise UserError(_("Orchida report download failed: %s") % exc) from exc
        ext = "csv" if self.report_format == "csv" else "json"
        mime = "text/csv" if ext == "csv" else "application/json"
        attachment = self.env["ir.attachment"].sudo().create({
            "name": f"orchida_tax_report_{self.date_from}_{self.date_to}.{ext}",
            "type": "binary",
            "datas": base64.b64encode(content),
            "mimetype": mime,
        })
        return {"type": "ir.actions.act_url", "url": f"/web/content/{attachment.id}?download=true", "target": "self"}
