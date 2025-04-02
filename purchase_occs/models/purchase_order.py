from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    state = fields.Selection(selection_add=[
        ('sm', 'En attente SM Support'),
        ('do', 'En attente Directeur(trice) des opérations'),
        ('president', 'En attente Président de filiale'),
        ('rejected', 'Rejeté')
    ], string='État de validation', default='draft', tracking=True)
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_compute_flow_id')
    nature_id = fields.Many2one("nature.depense", "Type", required=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    observation = fields.Text("Observations")
    date_validation = fields.Date("Date de validation")

    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            workflow = wrkflw_obj.search([('model_id.model', '=', self._name), ('active', '=', True),
                                          ('minimum_amount', '<=', res.amount_untaxed),
                                          ('maximum_amount', '>=', res.amount_untaxed)])
            res.flow_id = workflow

