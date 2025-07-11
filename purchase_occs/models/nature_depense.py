from odoo import fields, models, api


class NatureDepense(models.Model):
    _name = 'nature.depense'
    _description = 'Description'

    name = fields.Char("Libellé", required=True)
    code = fields.Char("Code", required=False)
    description = fields.Text("Description")
