from odoo import fields, models, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_distributor = fields.Boolean("Distributeur", default=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'company_id' in vals:
                self = self.with_company(vals['company_id'])
            identify = self.env['ir.sequence'].next_by_code(
                'res.partner')
            vals['company_registry'] = identify
            vals['ref'] = identify
        return super().create(vals_list)


