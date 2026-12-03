from odoo import fields, models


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
