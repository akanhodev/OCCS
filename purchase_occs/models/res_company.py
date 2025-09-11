from odoo import fields, models, api


class ResCompany(models.Model):
    _inherit = 'res.company'

    footer_page = fields.Binary("Footer Page")
    purchase_manager_user_id = fields.Many2one('res.users', string="Manager des achats")

    @api.model
    def _compute_all_saving(self):
        companies = self.search([])
        if companies:
            companies.compute_all_saving()
        # for res in self:
        #     res.compute_all_saving()
