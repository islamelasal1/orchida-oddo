import json

import requests

from odoo import _, fields, models
from odoo.exceptions import UserError


class ResCompany(models.Model):
    _inherit = "res.company"

    orchida_enabled = fields.Boolean(string="Orchida e-Invoicing Enabled")
    orchida_base_url = fields.Char(
        string="Connector URL",
        help="Base URL of the Orchida Odoo Connector service, e.g. https://connector.company.com",
    )
    orchida_api_key = fields.Char(
        string="Connector API Key",
        help="Company-scoped integration key issued by the connector (rotate from the dashboard).",
    )
    orchida_company_code = fields.Char(
        string="Orchida Company Code",
        help="Company code registered on the Orchida platform (used by incoming webhooks).",
    )
    orchida_webhook_secret = fields.Char(
        string="Webhook Secret",
        help="Shared HMAC-SHA256 secret used to verify incoming Orchida status webhooks.",
        groups="base.group_system",
    )
    orchida_dashboard_url = fields.Char(
        string="Operations Dashboard URL",
        compute="_compute_orchida_dashboard_url",
    )

    def _compute_orchida_dashboard_url(self):
        for company in self:
            company.orchida_dashboard_url = (company.orchida_base_url or "").rstrip("/") or False

    # ------------------------------------------------------------------
    # Connector transport (shared by moves, partners and wizards)
    # ------------------------------------------------------------------
    def _orchida_request(self, method, path, payload=None, raw=False):
        self.ensure_one()
        if not (self.orchida_enabled and self.orchida_base_url and self.orchida_api_key):
            raise UserError(_("Enable Orchida e-Invoicing and set the connector URL/API key first (Settings → Accounting)."))
        url = self.orchida_base_url.rstrip("/") + path
        resp = requests.request(
            method, url,
            headers={"X-API-Key": self.orchida_api_key, "Content-Type": "application/json"},
            data=json.dumps(payload) if payload is not None else None,
            timeout=15,
        )
        resp.raise_for_status()
        if raw:
            return resp.content
        return resp.json() if resp.content else {}

    def _orchida_connector_company_id(self):
        """Resolve this company's id on the connector via the scoped key (/me)."""
        self.ensure_one()
        me = self._orchida_request("GET", "/api/v1/me")
        company_id = (me or {}).get("company_id")
        if not company_id:
            raise UserError(_("The connector key is not company-scoped; use a company integration key."))
        return company_id
