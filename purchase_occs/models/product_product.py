from odoo import fields, models, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    type_offre = fields.Selection([("OSM", "OSM"), ("OSE", "OSE")], string="Type d'offre", default=False)
