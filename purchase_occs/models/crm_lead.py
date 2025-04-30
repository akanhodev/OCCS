from odoo import fields, models, api


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
