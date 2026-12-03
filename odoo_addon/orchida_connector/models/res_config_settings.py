from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    orchida_enabled = fields.Boolean(related="company_id.orchida_enabled", readonly=False)
    orchida_base_url = fields.Char(related="company_id.orchida_base_url", readonly=False)
    orchida_api_key = fields.Char(related="company_id.orchida_api_key", readonly=False)
    orchida_company_code = fields.Char(related="company_id.orchida_company_code", readonly=False)
    orchida_webhook_secret = fields.Char(related="company_id.orchida_webhook_secret", readonly=False)
