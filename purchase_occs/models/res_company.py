from odoo import fields, models, api


class ResCompany(models.Model):
    _inherit = 'res.company'

    footer_page = fields.Binary("Footer Page")
    purchase_manager_user_id = fields.Many2one('res.users', string="Manager des achats")
