from odoo import fields, models, api


class domaineBusiness(models.Model):
    _name = 'domaine.business'
    _description = 'Description'

    code = fields.Char("Code", required=True)
    name = fields.Char("Libellé", required=True)