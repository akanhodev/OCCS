from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    state = fields.Selection(selection_add=[
        ('sm', 'En attente SM Support'),
        ('do', 'En attente Directeur(trice) des opérations'),
        ('president', 'En attente Président de filiale'),
        ('rejected', 'Rejeté')
    ], string='État de validation', default='draft', tracking=True)
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    nature_id = fields.Many2one("nature.depense", "Type", required=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    observation = fields.Text("Observations")
    date_validation = fields.Date("Date de validation")
    final_state = fields.Boolean("Etat final", default=False)
    amount_untaxed_currency = fields.Float("Montant HT en XOF", required=False, compute='_compute_amount_currency', store=True)
    amount_before_savings = fields.Float("Montant avant saving")
    marge_saving = fields.Float("Montant saving", compute='_compute_marge_saving', store=True)
    perc_marge_saving = fields.Float("Pourcentage saving", compute='_compute_marge_saving', store=True)
    rejection_reason = fields.Text('Motif du rejet', required=False)
    date_reject = fields.Datetime("Date de rejet")
    rejected_by = fields.Many2one("res.users", "Rejeté par")
    check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    object = fields.Char("Objet", reauired=True)

    @api.onchange('amount_untaxed')
    def _onchange_amount_untaxed(self):
        for res in self:
            if res.amount_untaxed != 0 and res.amount_before_savings == 0:
                res.amount_before_savings = res.amount_untaxed

    def _compute_amount_currency(self):
        for order in self:
            amount = 0
            if order.company_id.currency_id:
                amount = order.currency_id._convert(
                    order.amount_untaxed,
                    order.company_id.currency_id,
                    order.company_id,
                    order.date_order or fields.Date.today()
                )
            order.amount_untaxed_currency = amount

    @api.depends('amount_before_savings')
    def _compute_marge_saving(self):
        for purchase in self:
            marge_saving = purchase.amount_before_savings -  purchase.amount_untaxed \
                if purchase.amount_before_savings > 0 else purchase.amount_untaxed
            if purchase.company_id.currency_id:
                amount = purchase.currency_id._convert(
                    purchase.marge_saving,
                    purchase.company_id.currency_id,
                    purchase.company_id,
                    purchase.date_order or fields.Date.today()
                )
            #purchase.amount_before_savings = purchase.amount_untaxed
            purchase.marge_saving = marge_saving
            purchase.perc_marge_saving = marge_saving / purchase.amount_before_savings * 100 if purchase.amount_before_savings > 0 else 0.0

    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            workflow = wrkflw_obj.search([('model_name', '=', self._name), ('active', '=', True),
                                          ('minimum_amount', '<=', res.amount_untaxed),
                                          ('maximum_amount', '>=', res.amount_untaxed)])
            res.flow_id = workflow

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

    def submit_to_validate(self):
        for res in self:
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', res.id)])
            if attachments:
                _logger.warning(res.state)
                transition = res.flow_id.get_transition(res.flow_id, res.state)
                if transition:
                    if transition.to_state.is_final:
                        res.button_confirm()
                        res.date_validation = fields.Date.today()
                        res.date_approve = fields.Date.today()
                    res.state = transition.to_state.code
                    res.final_state =  transition.to_state.is_final
                    if transition.send_email:
                        for template in transition.mail_template_ids:
                            res._manage_notification(template)
                else:
                    raise ValidationError("Aucune transition disponible")
            else:
                raise ValidationError("Les pièces jointes en obligatoires")

    def action_to_reject(self):
        self.ensure_one()
        #TODO : Add the notification to initiator
        return True

