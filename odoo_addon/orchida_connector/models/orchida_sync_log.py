from odoo import fields, models


class OrchidaSyncLog(models.Model):
    _name = "orchida.sync.log"
    _description = "Orchida e-Invoicing Sync Log"
    _order = "create_date desc, id desc"
    _rec_name = "event_type"

    move_id = fields.Many2one("account.move", string="Journal Entry", ondelete="cascade", index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)
    direction = fields.Selection([("outbound", "Outbound"), ("inbound", "Inbound")], default="outbound", required=True)
    event_type = fields.Char(required=True)
    from_state = fields.Char()
    to_state = fields.Char()
    detail = fields.Text()
    actor = fields.Char(default="orchida")
