from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.requisition'

    project_id = fields.Many2one('project.project', string='Projet', required=False)
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False)
    user_id = fields.Many2one(
        'res.users', string='Purchase Representative',
        default=lambda self: self.env.company.purchase_manager_user_id, check_company=True)
