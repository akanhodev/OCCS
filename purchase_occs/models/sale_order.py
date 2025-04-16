from odoo import fields, models, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)