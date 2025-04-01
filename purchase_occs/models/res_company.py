from odoo import fields, models, api


class ResCompany(models.Model):
    _inherit = 'res.company'

    footer_page = fields.Binary("Footer Page")
