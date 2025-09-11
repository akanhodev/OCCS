# models/disbursement_type.py

from odoo import fields, models


class DisbursementType(models.Model):
    _name = 'account.disbursement.type'
    _description = 'Type de décaissement'

    name = fields.Char('Nom', required=True)
    code = fields.Char('Code', required=True)
    active = fields.Boolean(default=True)
    note = fields.Text('Description')
    journal_id = fields.Many2one(
        'account.journal',
        string='Journal par défaut',
        domain=[('type', 'in', ['bank', 'cash'])]
    )