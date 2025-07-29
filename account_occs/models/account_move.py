from odoo import fields, models, api

import logging
_logger = logging.getLogger(__name__)

class AccountMove(models.Model):
    _inherit = 'account.move'
    _description = 'Description'

    sm_prescripteur_user_id = fields.Many2one('res.users', string="Prescripteur")
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    nature_id = fields.Many2one("nature.depense", "Type", required=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    state = fields.Selection(selection_add=[('sm', 'En attente de validation SM')])
    check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")

    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            amount_ht = res.amount_untaxed
            if res.pricelist_id.currency_id:
                if res.pricelist_id.currency_id != res.company_id.currency_id:
                    amount_ht = res.company_id.currency_id._convert(
                        max(amount_ht, 0),
                        self.company_id.currency_id,
                        self.company_id,
                        fields.Date.context_today(self)
                    )
            workflow = wrkflw_obj.search([('model_id.model', '=', self._name), ('active', '=', True),
                                          ('minimum_amount', '<=', amount_ht),
                                          ('maximum_amount', '>=', amount_ht)], limit=1)
            res.flow_id = workflow

    def send_to_validate(self):
        return True

    def _check_validation(self):
        for res in self:
            _logger.warning(res.state)
            res.check_validation = True
            transition = res.flow_id.get_transition(res.flow_id, res.state)
            if transition:
                # Vérifier les groupes de l'utilisateur
                user_groups_ids = self.env.user.groups_id.ids
                if transition.allowed_groups and not any(group.id in user_groups_ids for group in transition.allowed_groups):
                    res.check_validation = False

