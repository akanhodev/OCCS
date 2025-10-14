from odoo import fields, models, api


class AccountMove(models.Model):
    _inherit = 'account.move'

    type_impression = fields.Selection([('acompte', "Facture d'acompte"), ('total', 'Facture totale'),
                             ('solde', 'Facture de solde')], string="Type d'impression", default='total')
    objet = fields.Char("Objet", required=False)
    origin = fields.Char("Origine", required=False)
    reference_facture = fields.Char("Référence facture", required=False)

