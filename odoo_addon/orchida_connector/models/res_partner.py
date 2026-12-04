from odoo import _, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    def action_orchida_fix_profile(self):
        self.ensure_one()
        partner = self.commercial_partner_id
        return {
            "type": "ir.actions.act_window",
            "name": _("Orchida — Partner Tax Profile"),
            "res_model": "orchida.partner.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_partner_id": partner.id, "default_tax_id": partner.vat or ""},
        }
