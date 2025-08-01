from odoo import fields, models, api


class AccountMove(models.Model):
    _inherit = 'account.payment'

    reference_paiement = fields.Char("Reference Paiement", required=False)
    reference_facture = fields.Char("Reference Facture", required=False)
    
    
class AccountPayment(models.Model):
    _inherit = 'account.payment.term'
    code_payement_term = fields.Char("Code", required=False)

