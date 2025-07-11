from odoo import fields, models, api


class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    partner_bank_rib = fields.Char("RIB")
    partner_bank_swift = fields.Char("SWIFT")
    partner_bank_iban = fields.Char("IBAN")
