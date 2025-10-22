from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


import logging
_logger = logging.getLogger(__name__)

class AccountMove(models.Model):
    _inherit = 'account.move'

    #sm_prescripteur_user_id = fields.Many2one('res.users', string="Prescripteur")
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    final_state = fields.Boolean("Etat final", default=False)
    nature_id = fields.Many2one("nature.depense", "Type", required=False)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=False)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    rejection_reason = fields.Text('Motif du rejet', required=False)
    date_reject = fields.Datetime("Date de rejet")
    rejected_by = fields.Many2one("res.users", "Rejeté par")
    check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    state = fields.Selection(
        selection_add=[
            ('sm_validation', 'En attente validation SM'),
            ('accounting_review', 'En attente imputation comptable'),
            ('controller_validation', 'En attente validation Contrôleur'),
            ('do', 'En attente de validation DO'),
            ('president', "En attente de validation Président"),
            ('rejected', 'Rejeter')
        ],
        ondelete={
            'sm_validation': 'set default',
            'accounting_review': 'set default',
            'controller_validation': 'set default',
            'do': 'set default',
            'president': 'set default',
            'rejected': 'set default'
        }
    )

    # Champs uniquement pour les factures fournisseurs
    sm_prescripteur_user_id = fields.Many2one(
        'res.users',
        string="Senior Manager Prescripteur",
        domain="[('share', '=', False)]"
    )
    controller_user_id = fields.Many2one(
        'res.users',
        string="Contrôleur de Gestion",
        domain="[('share', '=', False)]"
    )
    validation_date = fields.Datetime("Date de validation")
    validation_history_ids = fields.One2many(
        'account.move.validation.history',
        'move_id',
        string="Historique des validations"
    )

    # Champs calculés
    is_supplier_invoice = fields.Boolean(
        compute='_compute_is_supplier_invoice',
        store=True
    )
    can_submit_to_sm = fields.Boolean(
        compute='_compute_action_rights'
    )
    can_sm_validate = fields.Boolean(
        compute='_compute_action_rights'
    )
    can_submit_to_controller = fields.Boolean(
        compute='_compute_action_rights'
    )
    can_controller_validate = fields.Boolean(
        compute='_compute_action_rights'
    )
    is_accounting_complete = fields.Boolean(
        compute='_compute_accounting_complete',
        string="Imputation comptable complète"
    )
    type_of_offer = fields.Selection([('ose', "OSE"), ('osm', 'OSM')], default=False, string="Activité")

    @api.depends('move_type')
    def _compute_is_supplier_invoice(self):
        """Détermine si c'est une facture fournisseur"""
        for record in self:
            record.is_supplier_invoice = record.move_type in ('in_invoice', 'in_refund')

    @api.depends('state', 'sm_prescripteur_user_id', 'controller_user_id', 'is_supplier_invoice')
    def _compute_action_rights(self):
        for record in self:
            # Initialisation par défaut
            record.can_submit_to_sm = False
            record.can_sm_validate = False
            record.can_submit_to_controller = False
            record.can_controller_validate = False

            # Vérification uniquement pour les factures fournisseurs
            if record.is_supplier_invoice:
                record.can_submit_to_sm = (
                        record.state == 'draft' and
                        record.sm_prescripteur_user_id
                )

                record.can_sm_validate = (
                        record.state == 'sm_validation' and
                        record.env.user == record.sm_prescripteur_user_id
                )

                record.can_submit_to_controller = (
                        record.state == 'accounting_review' and
                        record.is_accounting_complete and
                        record.controller_user_id
                )

                record.can_controller_validate = (
                        record.state == 'controller_validation' and
                        record.env.user == record.controller_user_id
                )

    @api.depends('invoice_line_ids.account_id')
    def _compute_accounting_complete(self):
        for record in self:
            if record.is_supplier_invoice:
                record.is_accounting_complete = all(
                    line.account_id for line in record.invoice_line_ids
                )
            else:
                record.is_accounting_complete = True

    def action_submit_to_sm(self):
        self.ensure_one()
        if not self.is_supplier_invoice:
            raise ValidationError(_("Cette action n'est disponible que pour les factures fournisseurs."))
        if not self.can_submit_to_sm:
            raise ValidationError(_("Vous n'avez pas les droits pour soumettre cette facture au Senior Manager."))

        self.write({'state': 'sm_validation'})
        self._create_validation_history('submit_sm')
        self._notify_sm()
        return True


    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            workflow = False
            amount_ht = res.amount_untaxed
            if res.currency_id:
                if res.currency_id != res.company_id.currency_id:
                    amount_ht = res.company_id.currency_id._convert(
                        max(amount_ht, 0),
                        self.company_id.currency_id,
                        self.company_id,
                        res.amount_untaxed or fields.Date.context_today(self)
                    )
            workflows = wrkflw_obj.search([('model_id.model', '=', self._name), ('active', '=', True),
                                          ('minimum_amount', '<=', amount_ht),
                                          ('maximum_amount', '>=', amount_ht)])
            _logger.warning(workflows)
            if workflows:
                workflow = workflows.search([('value_specific_field', '=', res.move_type)], limit=1)
            res.flow_id = workflow

    def validate_sale_and_submit(self):
        for res in self:
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', res.id)])
            if attachments:
                _logger.warning(res.state)
                transition = res.flow_id.get_transition(res.flow_id, res.state)
                if transition:
                    if transition.to_state.is_final:
                        res.action_post()
                    else:
                        res.state = transition.to_state.code
                    res.final_state = transition.to_state.is_final
                    if transition.mail_template_ids:
                        for template in transition.mail_template_ids:
                            res._manage_notification(template)
                else:
                    raise ValidationError("Aucune transition disponible")
            else:
                raise ValidationError("Les pièces jointes sont obligatoires")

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


class AccountMoveValidationHistory(models.Model):
    _name = 'account.move.validation.history'
    _description = 'Historique des validations de factures'
    _order = 'date desc'

    move_id = fields.Many2one('account.move', string='Facture', required=True)
    user_id = fields.Many2one('res.users', string='Utilisateur', required=True)
    date = fields.Datetime('Date', required=True)
    action = fields.Selection([
        ('submit_sm', 'Soumis au SM'),
        ('sm_validate', 'Validé par SM'),
        ('submit_controller', 'Soumis au contrôleur'),
        ('validate', 'Validé')
    ], string='Action', required=True)
