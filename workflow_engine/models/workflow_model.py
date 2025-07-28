import logging
from odoo import models, fields, api, exceptions, _
from odoo.tools.safe_eval import safe_eval
from datetime import datetime
import time

_logger = logging.getLogger(__name__)


class WorkflowModel(models.Model):
    _name = 'workflow.model'
    _description = 'Modèle de Workflow'
    _rec_name = 'name'
    _order = 'sequence, name'

    sequence = fields.Integer(default=10, help="Ordre d'affichage")
    name = fields.Char(
        string='Nom',
        required=True,
        index=True,
        translate=True)
    model_id = fields.Many2one(
        'ir.model',
        string='Modèle concerné',
        required=True,
        ondelete='cascade')
    model_name = fields.Char("Modèle name", related='model_id.model')
    state_field = fields.Char(string='Champ État', required=True, default='validation_state')
    states = fields.One2many('workflow.state', 'workflow_id', string='États')
    transitions = fields.One2many('workflow.transition', 'workflow_id', string='Transitions')
    used_specifc_flied = fields.Boolean('Utilisé un champ spécifique', default=False)
    specifc_flied = fields.Char('Champ spécifique', default=False)
    amount_field = fields.Char(
        string='Champ Montant',
        help="Nom du champ contenant le montant à contrôler (ex: amount_total)"
    )
    use_amount_control = fields.Boolean(
        string='Utiliser le contrôle de montant',
        default=False
    )
    minimum_amount = fields.Monetary(
        string='Montant minimum',
        currency_field='company_currency_id',
        default=0.0
    )
    maximum_amount = fields.Monetary(
        string='Montant maximum',
        currency_field='company_currency_id',
        default=50000000
    )
    company_id = fields.Many2one(
        'res.company',
        string='Société',
        required=True,
        default=lambda self: self.env.company
    )
    company_currency_id = fields.Many2one(
        'res.currency',
        string='Devise',
        related='company_id.currency_id',
        readonly=True
    )
    active = fields.Boolean(default=True)
    note = fields.Text(string='Notes')

    _sql_constraints = [
        ('unique_model_company', 'unique(name, model_id, company_id)',
         'Un seul workflow par modèle et par société est autorisé'),
        ('amount_range_check', 'check(maximum_amount > minimum_amount)',
         'Le montant maximum doit être supérieur au montant minimum')
    ]

    @api.constrains('use_amount_control', 'amount_field', 'minimum_amount', 'maximum_amount')
    def _check_amount_configuration(self):
        for workflow in self:
            if not workflow.use_amount_control:
                continue

            if not workflow.amount_field:
                raise exceptions.ValidationError(_(
                    "Le champ montant est requis lorsque le contrôle de montant est activé"
                ))

            try:
                model = self.env[workflow.model_id.model]
                if workflow.amount_field not in model._fields:
                    raise exceptions.ValidationError(_(
                        "Le champ %(field)s n'existe pas dans le modèle %(model)s"
                    ) % {
                                                         'field': workflow.amount_field,
                                                         'model': workflow.model_id.name
                                                     })

                field = model._fields[workflow.amount_field]
                if field.type not in ('float', 'monetary', 'integer'):
                    raise exceptions.ValidationError(_(
                        "Le champ %(field)s doit être de type numérique"
                    ) % {'field': workflow.amount_field})

            except KeyError:
                raise exceptions.ValidationError(_(
                    "Le modèle %(model)s n'est pas accessible"
                ) % {'model': workflow.model_id.name})

    @api.onchange('model_id')
    def _onchange_model_id(self):
        """Réinitialise les champs liés au modèle lors du changement"""
        if self.model_id:
            self.state_field = 'validation_state'
            self.amount_field = False

    def get_transition(self, workflow_id, state):
        state_id =  self.env['workflow.state'].search([('code', '=', state), ('workflow_id', '=', workflow_id.id)])
        _logger.warning(state_id.name)
        if state_id:
            transition = self.env['workflow.transition'].search([('from_state', '=', state_id.id)])
            if transition:
                return transition
        return False


class WorkflowMixin(models.AbstractModel):
    _name = 'workflow.mixin'
    _description = 'Mixin de Workflow'

    def get_available_transitions(self):
        """
        Retourne les transitions disponibles pour l'enregistrement courant
        """
        self.ensure_one()
        workflow = self.flow_id

        if not workflow:
            return self.env['workflow.transition']

        try:
            current_state = self[workflow.state_field]
        except KeyError:
            _logger.error(f"Champ d'état {workflow.state_field} non trouvé dans {self._name}")
            return self.env['workflow.transition']

        transitions = self.env['workflow.transition'].search([
            ('workflow_id', '=', workflow.id),
            ('from_state.code', '=', current_state)
        ])

        return self._filter_valid_transitions(workflow, transitions)

    def _filter_valid_transitions(self, workflow, transitions):
        """Filtre les transitions selon les droits et conditions"""
        self.ensure_one()
        user_groups_ids = self.env.user.groups_id.ids
        valid_transitions = self.env['workflow.transition']

        for transition in transitions:
            if not self._is_transition_valid(workflow, transition, user_groups_ids):
                continue
            valid_transitions += transition

        return valid_transitions

    def _is_transition_valid(self, workflow, transition, user_groups_ids):
        """Vérifie si une transition est valide"""
        # Vérification des groupes
        if transition.allowed_groups and not (set(transition.allowed_groups.ids) & set(user_groups_ids)):
            return False

        # Vérification des conditions
        if transition.condition:
            try:
                ctx = {
                    'record': self,
                    'env': self.env,
                    'user': self.env.user,
                    'time': time,
                    'datetime': datetime,
                }
                if not safe_eval(transition.condition, ctx, mode='eval'):
                    return False
            except Exception as e:
                _logger.error(f"Erreur d'évaluation de condition: {e}")
                return False

        # Vérification des montants
        if workflow.use_amount_control and workflow.amount_field:
            return self._check_amount_level(workflow, transition)

        return True

    def apply_workflow_transition(self, transition_id):
        """Applique une transition de workflow"""
        self.ensure_one()
        transition = self.env['workflow.transition'].browse(transition_id)

        if not transition.exists():
            raise exceptions.ValidationError(_("Transition invalide"))

        if transition not in self.get_available_transitions():
            raise exceptions.ValidationError(_("Cette transition n'est pas disponible"))

        return transition.apply_transition(self)