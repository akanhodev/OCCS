# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class AccountJournal(models.Model):
    _inherit = 'account.journal'
    _description = 'Journal de Comptabilité'
    
    bank_code = fields.Char(
        string='Code Bancaire',
        help='Code d\'identification de la banque',
        size=20,
        tracking=True
    )
    @api.constrains('bank_code')
    def _check_bank_code(self):
        for record in self:
            if record.bank_code and len(record.bank_code) < 3:
                raise ValidationError("Le code bancaire doit contenir au moins 3 caractères.")

    @api.onchange('bank_code')
    def _onchange_bank_code(self):
        if self.bank_code:
            self.bank_code = self.bank_code.upper().strip()