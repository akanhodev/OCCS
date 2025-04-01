from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    validation_state = fields.Selection([
        ('draft', 'À soumettre'),
        ('sm', 'En attente SM Support'),
        ('do', 'En attente Directeur(trice) des opérations'),
        ('president', 'En attente Président de filiale'),
        ('validated', 'Validé'),
        ('rejected', 'Rejeté')
    ], string='État de validation', default='draft', tracking=True)
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_compute_flow_id')
    nature_id = fields.Many2one("nature.depense", "Type", required=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    observation = fields.Text("Observations")
    date_validation = fields.Date("Date de validation")


    @api.depends('validation_state', 'amount_untaxed')
    def _compute_flow_id(self):
        self.ensure_one()
        wrkfw_obj = self.env['workflow.model']
        flux_id = wrkfw_obj.search([('model_id.model', '=', self._name), ('active', '=', True),
                ('minimum_amount', '<=', self.amount_untaxed), ('maximum_amount', '>=', self.amount_untaxed)], limit=1)
        if flux_id:
            self.flow_id = flux_id.id
        else:
            self.flow_id = False

