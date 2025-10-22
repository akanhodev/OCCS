from odoo import models, fields


class PNMMappingConfiguration(models.Model):
    _name = "pnm.mapping.setting"
    _description = "Configuration mapping PNM"

    account_source = fields.Char("Compte source")
    account_destination = fields.Char("Compte destination")
    active = fields.Boolean("Actif(ve)", default=True)