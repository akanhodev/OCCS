from odoo import models, fields

class PNMConfiguration(models.Model):
    _name = "pnm.configuration"
    _description = "Configuration des colonnes PNM"

    name = fields.Char("Nom du champ", required=True)
    position_start = fields.Integer("Position début (0-index)", required=True)
    position_end = fields.Integer("Position fin (exclu)", required=True)
    is_montant = fields.Boolean("Est Montant ?", default=False)
    is_date = fields.Boolean("Est une date ?", default=False)
