from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'product.category'

    code = fields.Char("Code catégorie", required=True)
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False)