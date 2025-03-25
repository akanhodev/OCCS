# models/helpdesk_rootcause.py
from odoo import models, fields, api


class HelpdeskRootcause(models.Model):
    _name = 'helpdesk.rootcause'
    _description = 'Cause racine des tickets'
    _order = 'sequence, name'

    name = fields.Char('Nom', required=True)
    sequence = fields.Integer('Séquence', default=10)
    active = fields.Boolean('Actif', default=True)
    description = fields.Text('Description')