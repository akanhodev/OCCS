from lxml import etree

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)

SUBSCRIPTION_STATES = [
    ('1_draft', 'Quotation'),  # Quotation for a new subscription
    ('2_renewal', 'Renewal Quotation'),  # Renewal Quotation for existing subscription
    ('3_progress', 'In Progress'),  # Active Subscription or confirmed renewal for active subscription
    ('4_paused', 'Paused'),  # Active subscription with paused invoicing
    ('5_renewed', 'Renewed'),  # Active or ended subscription that has been renewed
    ('6_churn', 'Churned'),  # Closed or ended subscription
    ('7_upsell', 'Upsell'),  # Quotation or SO upselling a subscription
]

class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.ticket'


    reason_id = fields.Many2one(
        'helpdesk.reason',
        string='Motif',
        tracking=True,
        domain="[('domaine_id', '=', domaine_id), ('type_motif', '=', '0')]",
    )
    sub_reason_id = fields.Many2one(
        'helpdesk.reason',
        string='Sous-motif',
        tracking=True,
        #domain="[('parent_id', '=', reason_id), ('domaine_id', '=', domaine_id)]"
        domain="[('parent_id', '=', reason_id), ('type_motif', '=', '1')]",
    )

    escalation_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe d\'escalade',
        tracking=True,
    )

    escalation_count = fields.Integer(
        string='Nombre d\'escalades',
    )

    saler_user_id = fields.Many2one(
        'res.users',
        string='Commercial(e)',
        tracking=True,
        default=lambda self: self.env.user.id,
    )

    plaignant = fields.Char(
        string='Nom et prenoms du plaignant',
    )

    plaignant_phone = fields.Char(
        string='Téléphone du plaignant',
    )
    contract_id = fields.Many2one('sav.contract', string="Référence Abonnement",
                                  #domain="[('partner_id', '=', partner_id),('state', '=', 'active')]",
                                  required=False)
    product_id = fields.Many2one('sav.contract.line', string='Produit/Service concerné',
                                 domain="[('contract_id', '=', contract_id)]", required=False)
    rootcause_id = fields.Many2one('helpdesk.rootcause', string='Catégorie de rootcause', required=False,)
    rootcause = fields.Char('Root cause', required=False)
    resolution_details = fields.Text('Détails de la résolution',
                                     help="Expliquez comment le ticket a été résolu")
    resolution_date = fields.Datetime('Date de résolution', readonly=True)
    gravity = fields.Selection([('24', "24H"), ('48', "48H"), ('72', "72H")],
                               string="Gravité", required=True)
    current_escalation_start = fields.Datetime(string='Début de l\'étape courante')
    reason_escalade = fields.Text(
        string='Raison de l\'escalade',
        required=False,
    )
    type_operation = fields.Selection([('escalade', "Escalade"), ('reassignation', "Reassignation")], default='escalade',
                            string="Type d'opération", required=False)
    resolution_time = fields.Float(
        string="Temps de résolution",
        help="Temps total (en heures) pris pour résoudre le ticket",
        compute='_compute_resolution_time',
        store=True
    )
    assignment_time = fields.Float(
        string="Temps d'affectation",
        help="Temps (en heures) pris pour affecter le ticket à un agent",
        compute='_compute_assignment_time',
        store=True
    )
    first_escalation_date = fields.Datetime(
        string='Date première escalade',
        readonly=True,
        tracking=True,
        help='Date de la première escalade du ticket'
    )
    first_assignment_date = fields.Datetime(
        string='Date première assignation',
        readonly=True,
        tracking=True,
        help='Date de la première escalade du ticket'
    )

    time_to_escalation = fields.Float(
        string='Temps avant escalade (heures)',
        compute='_compute_time_to_escalation',
        store=True,
        help='Temps écoulé entre la création du ticket et la première escalade'
    )

    frequence = fields.Selection([('alea', "Aléatoire"), ('syst', "Systématique")], string="Fréquence", default='alea')
    impact = fields.Text('Impact', required=False)
    observation = fields.Text('Observation', required=False)
    type_intervention = fields.Selection([('materiel', "Matériel"), ('logiciel', "Logiciel"), ('other', "Autres")],
                                         string="Type d'intervention", required=False)
    niveau_impact = fields.Selection([('critique', "Critique"), ('majeur', "Majeur"), ('mineur', "Mineur")],
                                         string="Niveau d'impact", required=False, default='critique')
    user_id = fields.Many2one(
        'res.users', string='Créé par',
        #compute='_compute_user_and_stage_ids',
        #store=True,
        readonly=False, tracking=True,
        default=lambda self: self.env.user.id
        #domain=lambda self: [('groups_id', 'in', self.env.ref('helpdesk.group_helpdesk_user').id)]
    )
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
    start_date = fields.Date(related="contract_id.start_date", string='Date de début', store=True)
    end_date = fields.Date(related="contract_id.end_date", string='Date de fin', store=True)
    etat_contact = fields.Selection(related='contract_id.state', store=True, string='État du contrat')
    escalation_history_ids = fields.One2many(
        comodel_name='helpdesk.ticket.escalation.history',
        inverse_name='ticket_id',
        string='Historique des escalades'
    )
    action_done_history_ids = fields.One2many(
        comodel_name='helpdesk.ticket.action.done_history',
        inverse_name='ticket_id',
        string='Historique des actions menées'
    )
    return_reason_ids = fields.One2many(
        comodel_name='helpdesk.return.reason',
        inverse_name='ticket_id',
        string='Historique des retours'
    )
    ref_telco = fields.Char(string="Référence Telco")
    address_id = fields.Many2one("res.partner", string="Adresse",
                                 domain="[('parent_id', '=', partner_id)]",
                                 help="Adresse de facturation du client pour ce ticket")
    type_reclamation = fields.Selection([('osm', "OSM"), ('ose', "OSE")],
                                         string="Type de réclamation", default='osm')
    order_id = fields.Many2one('sale.order', string="Référence Abonnement", domain="[('is_subscription', '=', True)]",
                               required=False)
    order_line_id = fields.Many2one('sale.order.line', string="Produit/Service concerné",
                               domain="[('product_template_id.recurring_invoice', '=', True),('order_id.is_subscription', '=', True),('order_id', '=', order_id)]")
    subscription_end_date = fields.Date(string='Fin abonnement')
    subscription_state = fields.Selection(related='order_id.subscription_state', store=True, string='État du contrat')
    is_start = fields.Boolean(compute="_compute_stage", store=True)
    is_stage_closed = fields.Boolean(compute="_compute_stage", store=True)
    is_stage_solve = fields.Boolean(compute="_compute_stage", store=True)
    is_in_progress = fields.Boolean(compute="_compute_stage", store=True)
    is_cancel = fields.Boolean(compute="_compute_stage", store=True)
    is_in_hold = fields.Boolean(compute="_compute_stage", store=True)
    is_returned = fields.Boolean(compute="_compute_stage", store=True)


    @api.onchange('contract_id')
    def _get_contract_id(self):
        for rec in self:
            if rec.contract_id :
                rec.partner_id = rec.contract_id.partner_id.id

    @api.onchange('order_id')
    def _get_order_id(self):
        for rec in self:
            if rec.order_id:
                #raise ValidationError(_("Vous ne pouvez pas Escalader un ticket à une même équipe !"))
                rec.partner_id = rec.order_id.partner_id.id
                rec.subscription_end_date = rec.order_id.end_date

    @api.onchange('team_id')
    def _get_domaine_id(self):
        for rec in self:
            if rec.team_id and rec.team_id.domaine_id:
                rec.domaine_id = rec.team_id.domaine_id.id

    @api.depends('team_id')
    def _compute_user_and_stage_ids(self):
        for rec in self:
            rec.user_id = self.env.user.id
        """for ticket in self.filtered(lambda ticket: ticket.team_id):
            if not ticket.user_id:
                ticket.user_id = ticket.team_id._determine_user_to_assign()[ticket.team_id.id]
            if not ticket.stage_id or ticket.stage_id not in ticket.team_id.stage_ids:
                ticket.stage_id = ticket.team_id._determine_stage()[ticket.team_id.id]"""

    @api.depends('stage_id')
    def _compute_stage(self):
        for rec in self:
            if rec.stage_id.is_start:
                rec.is_start = rec.stage_id.is_start
                rec.is_in_progress = False
                rec.is_stage_closed = False
                rec.is_stage_solve = False
                rec.is_cancel = False
                rec.is_in_hold = False
                rec.is_returned = False
            if rec.stage_id.is_close:
                rec.is_stage_closed = rec.stage_id.is_close
                if not rec.resolution_details:
                    raise ValidationError("Veuillez renseigner les détails de la résolution avant de clôturer le ticket.")
                rec.is_in_progress = False
                rec.is_stage_solve = False
                rec.is_cancel = False
                rec.is_start = False
                rec.is_in_hold = False
                rec.is_returned = False
            if rec.stage_id.is_in_progress:
                rec.is_in_progress = rec.stage_id.is_in_progress
                rec.is_stage_closed = False
                rec.is_stage_solve = False
                rec.is_cancel = False
                rec.is_start = False
                rec.is_in_hold = False
                rec.is_returned = False
            if rec.stage_id.is_solved:
                rec.is_stage_solve = rec.stage_id.is_solved
                #Vérification des champs obligatoires pour la clôture
                mandatory_fields = {
                    'rootcause_id': _('Catégorie Cause racine'),
                    'rootcause': _('Cause racine'),
                    'resolution_details': _('Détails de la résolution'),
                    'gravity': _('Gravité'),
                    'impact': _('Impact'),
                }
                missing_fields = []
                for field, label in mandatory_fields.items():
                    if not self[field]:
                        missing_fields.append(label)

                if missing_fields:
                    raise ValidationError(_(
                        'Veuillez remplir les champs obligatoires suivants avant de clôturer le ticket :\n'
                        '%s'
                    ) % '\n'.join(f'- {field}' for field in missing_fields))
                rec.is_in_progress = False
                rec.is_stage_closed = False
                rec.is_cancel = False
                rec.is_start = False
                rec.is_in_hold = False
                rec.is_returned = False
            if rec.stage_id.is_cancel:
                rec.is_cancel = rec.stage_id.is_cancel
                rec.is_stage_closed = False
                rec.is_in_progress = False
                rec.is_stage_solve = False
                rec.is_start = False
                rec.is_in_hold = False
                rec.is_returned = False
            if rec.stage_id.is_in_hold:
                rec.is_in_hold = rec.stage_id.is_in_hold
                rec.is_stage_closed = False
                rec.is_in_progress = False
                rec.is_stage_solve = False
                rec.is_cancel = False
                rec.is_start = False
                rec.is_returned = False
            if rec.stage_id.is_returned:
                rec.is_returned = rec.stage_id.is_returned
                rec.is_stage_closed = False
                rec.is_in_progress = False
                rec.is_stage_solve = False
                rec.is_cancel = False
                rec.is_start = False
                rec.is_in_hold = False


    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)

        if view_type == 'form' and options.get('res_id'):
            record = self.browse(options['res_id'])
            if record.exists() and record.stage_id.is_close:
                _logger.info("🔒 Ticket %s en lecture seule (étape fermée)", record.id)

                root = etree.fromstring(arch)

                # Ajout dynamique de readonly sur tous les champs
                for field in root.xpath(".//field"):
                    # Ne pas écraser les champs déjà readonly
                    if not field.get('readonly'):
                        field.set("readonly", "1")

                # Désactiver la création/édition/suppression du formulaire
                root.set("edit", "false")
                root.set("create", "false")
                root.set("delete", "false")

                arch = etree.tostring(root, encoding='unicode')

        return arch, view

    @api.depends('create_date', 'first_escalation_date')
    def _compute_time_to_escalation(self):
        """
        Calcule le temps écoulé entre la création du ticket et sa première escalade
        """
        for ticket in self:
            if ticket.create_date and ticket.first_escalation_date:
                time_diff = ticket.first_escalation_date - ticket.create_date
                # Conversion en heures avec 2 décimales
                ticket.time_to_escalation = round(time_diff.total_seconds() / 3600.0, 2)
            else:
                ticket.time_to_escalation = 0.0

    @api.onchange('reason_id')
    def _onchange_reason(self):
        for ticket in self:
            ticket.gravity = ticket.reason_id.gravity
            ticket.sub_reason_id = False
            if ticket.reason_id.niveau_impact:
                ticket.niveau_impact = ticket.reason_id.niveau_impact

    @api.onchange('sub_reason_id')
    def _onchange_sub_reason(self):
        for ticket in self:
            ticket.gravity = ticket.sub_reason_id.gravity

    @api.depends('create_date', 'resolution_date')
    def _compute_resolution_time(self):
        for ticket in self:
            if ticket.create_date and ticket.resolution_date:
                delta = ticket.resolution_date - ticket.create_date
                ticket.resolution_time = delta.total_seconds() / 3600  # Conversion en heures
            else:
                ticket.resolution_time = 0.0

    @api.depends('create_date', 'first_assignment_date')
    def _compute_assignment_time(self):
        for ticket in self:
            if ticket.create_date and ticket.first_assignment_date:
                delta = ticket.first_assignment_date - ticket.create_date
                ticket.assignment_time = delta.total_seconds() / 3600  # Conversion en heures
            else:
                ticket.assignment_time = 0.0

    def unlink(self):
        """
        Override the unlink method to prevent deletion of tickets
        """
        for ticket in self:
            if ticket.stage_id.is_close:
                raise UserError(_("Vous ne pouvez pas supprimer un ticket qui est déjà clôturé."))
        return super(HelpdeskTicket, self).unlink()


    def write(self, vals):
        # Création d'une entrée dans l'historique lors d'un changement d'étape ou d'équipe
        for ticket in self:
            if 'stage_id' in vals or 'team_id' in vals or 'user_id' in vals:
                # Fermer l'entrée précédente
                current_history = self.env['helpdesk.ticket.escalation.history'].search([
                    ('ticket_id', '=', ticket.id),
                    ('date_end', '=', False)
                ], limit=1)

                if current_history:
                    current_history.write({
                        'date_end': fields.Datetime.now(),
                    })

                # Créer une nouvelle entrée
                self.env['helpdesk.ticket.escalation.history'].create({
                    'ticket_id': ticket.id,
                    'team_id': vals.get('team_id', ticket.team_id.id),
                    'stage_id': vals.get('stage_id', ticket.stage_id.id),
                    'user_id': vals.get('user_id', ticket.user_id.id),
                    'date_start': fields.Datetime.now(),
                    'reason': vals.get('reason_escalade'),
                    'type_operation': vals.get('type_operation'),
                })

        return super(HelpdeskTicket, self).write(vals)

    def action_escalate_ticket(self):
        self.ensure_one()
        # Vérification des champs obligatoires
        if not self.reason_escalade:
            raise ValidationError(_("Veuillez spécifier la raison de l'escalade."))

        # Si c'est la première escalade, on enregistre la date
        if not self.first_escalation_date:
            self.first_escalation_date = fields.Datetime.now()

        # Mise à jour du compteur d'escalade
        self.escalation_count += 1

        # Création d'une entrée dans l'historique
        current_history = self.env['helpdesk.ticket.escalation.history'].search([
            ('ticket_id', '=', self.id),
            ('date_end', '=', False)
        ], limit=1)

        if current_history:
            current_history.write({
                'date_end': fields.Datetime.now(),
            })

        # Création de la nouvelle entrée
        self.env['helpdesk.ticket.escalation.history'].create({
            'ticket_id': self.id,
            'team_id': self.team_id.id,
            'stage_id': self.stage_id.id,
            'user_id': self.user_id.id,
            'date_start': fields.Datetime.now(),
            'reason': self.reason_escalade,
            'type': self.type_operation,
        })

        # Message dans le chatter
        escalation_info = _("""
                Ticket escaladé<br/>
                <strong>Équipe d'escalade :</strong> %s<br/>
                <strong>Raison :</strong> %s<br/>
                <strong>Temps avant escalade :</strong> %.2f heures
            """) % (
            self.escalation_team_id.name,
            self.reason_escalade,
            self.time_to_escalation
        )

        self.message_post(
            body=escalation_info,
            message_type='notification'
        )

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Escalade'),
                'message': _('Le ticket a été escaladé avec succès à l\'équipe %s') % self.escalation_team_id.name,
                'type': 'success',
                'sticky': False,
            }
        }

    def action_assign_to_level2(self):
        self.ensure_one()
        if not self.team_id:
            return {
                'warning': {
                    'title': _('Attention'),
                    'message': _('Veuillez d\'abord sélectionner une équipe.')
                }
            }

        # Mise à jour du stage et de l'équipe
        stage_l2 = self.env['helpdesk.stage'].search([
            ('team_ids', 'in', self.team_id.ids),
            ('is_level2', '=', True)  # Vous devez ajouter ce champ dans helpdesk.stage
        ], limit=1)

        if stage_l2:
            self.stage_id = stage_l2.id

        # Obtenir tous les membres de l'équipe
        team_members = self.team_id.member_ids

        # Envoi de la notification
        if team_members:
            template = self.env.ref('helpdesk.mail_template_ticket_level2_assignment')
            for member in team_members:
                template.with_context(team_member=member).send_mail(
                    self.id,
                    force_send=True,
                    email_values={'recipient_ids': [(4, member.partner_id.id)]}
                )

        return True

    def write(self, vals):
        # Si le ticket passe à l'état fermé
        if vals.get('stage_id'):
            new_stage = self.env['helpdesk.stage'].browse(vals['stage_id'])
            if new_stage.is_close:
                for ticket in self:
                    if not ticket.resolution_details:
                        raise ValidationError("Veuillez renseigner les détails de la résolution avant de clôturer le ticket.")
                    # Envoi de l'email de clôture
                    ticket._send_closure_email()
        return super().write(vals)

    def _send_closure_email(self):
        """Envoie l'email de clôture au plaignant"""
        self.ensure_one()
        template = self.env.ref('helpdesk_occs.email_template_ticket_closed')
        if self.partner_id and self.partner_id.email:
            template.send_mail(self.id, force_send=True)

    @api.onchange('reason_id')
    def _onchange_reason_id(self):
        if self.reason_id:
            self.priority = self.reason_id.priority
            if self.reason_id.team_id:
                self.team_id = self.reason_id.team_id

    def _can_assign_to_self(self):
        """Vérifie si le ticket peut être assigné à l'utilisateur courant"""
        self.ensure_one()
        return not self.user_id and self.env.user.id != self.user_id.id

    def action_assign_to_me(self):
        """
        Méthode pour s'assigner le ticket à l'utilisateur courant
        """
        self.ensure_one()
        vals = {
            'user_id': self.env.user.id,
            'first_assignment_date': fields.Datetime.now() if not self.first_assignment_date else self.first_assignment_date
        }

        # Si une équipe par défaut est configurée pour l'utilisateur
        #if self.env.user.helpdesk_team_id:
        #    vals['team_id'] = self.env.user.helpdesk_team_id.id

        return self.write(vals)

    def action_assign_ticket(self):
        """Ouvre un wizard pour assigner le ticket à un autre utilisateur"""
        self.ensure_one()
        return {
            'name': 'Assigner le ticket',
            'type': 'ir.actions.act_window',
            'res_model': 'helpdesk.ticket.assign.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
                'default_team_id': self.team_id.id,
            }
        }

    def _send_closure_email(self):
        """
        Envoie un email de notification de clôture au client
        """
        self.ensure_one()
        template = self.env.ref('helpdesk.ticket_closure_email_template', raise_if_not_found=False)

        if not template:
            # Création du template si non existant
            template = self.env['mail.template'].create({
                'name': 'Notification de clôture de ticket',
                'model_id': self.env['ir.model']._get('helpdesk.ticket').id,
                'subject': '{{ object.company_id.name }} - Ticket #{{ object.id }} clôturé',
                'email_from': '{{ user.email_formatted }}',
                'partner_to': '{{ object.partner_id.id }}',
                'lang': '{{ object.partner_id.lang }}',
                'auto_delete': True,
                'body_html': '''
                    <div style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; font-size: 13px;">
                            Bonjour {{ object.partner_id.name }},<br/><br/>
                            Votre ticket #{{ object.id }} - "{{ object.name }}" a été clôturé.<br/><br/>
                            <strong>Détails de la résolution :</strong><br/>
                            {{ object.resolution_details }}<br/><br/>
                            <strong>Cause racine :</strong><br/>
                            {{ object.rootcause_id.name }}<br/><br/>
                            Nous vous remercions de votre confiance.<br/><br/>
                            Cordialement,<br/>
                            L'équipe {{ object.team_id.name }}
                        </p>
                    </div>
                '''
            })
            # Création de la référence externe pour une utilisation future
            self.env['ir.model.data'].create({
                'name': 'ticket_closure_email_template',
                'module': 'helpdesk',
                'model': 'mail.template',
                'res_id': template.id,
            })

        # Contexte pour l'envoi de l'email
        email_ctx = {
            'default_model': 'helpdesk.ticket',
            'default_res_id': self.id,
            'default_use_template': bool(template),
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'mark_so_as_sent': True,
            'custom_layout': 'mail.mail_notification_light',
        }

        return template.with_context(email_ctx).send_mail(self.id, force_send=True)

    def _send_assigned_email(self, user_id):
        """
        Envoie un email de notification de clôture au client
        """
        self.ensure_one()
        # Création du template si non existant
        template = self.env.ref('helpdesk.ticket_closure_email_assigned', raise_if_not_found=False)
        if not template:
            template = self.env['mail.template'].create({
                'name': "Helpdesk: Notification d'assignation de ticket",
                'model_id': self.env['ir.model']._get('helpdesk.ticket').id,
                'subject': '{{ object.company_id.name }} - Ticket #{{ object.id }} Assigné',
                'email_from': '{{ user.email_formatted }}',
                'partner_to': '{{ %s }}' % user_id.partner_id.id,
                #'lang': '{{ %s }}' % user_id.partner_id.lang,
                'auto_delete': True,
                'body_html': '''
                    <div style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; font-size: 13px;">
                            Bonjour %s ,<br/><br/>
                            le ticket de référence %s vous a été assigné.<br/><br/>
                        </p>
                    </div>
                ''' % (user_id.name, self.name)
            })

            # Contexte pour l'envoi de l'email
        email_ctx = {
            'default_model': 'helpdesk.ticket',
            'default_res_id': self.id,
            'default_use_template': bool(template),
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'mark_so_as_sent': True,
            'custom_layout': 'mail.mail_notification_light',
        }

        return template.with_context(email_ctx).send_mail(self.id, force_send=True)

    def _send_assigned_team_email(self, team_id):
        """
        Envoie un email de notification de clôture au client
        """
        self.ensure_one()
        # Création du template si non existant
        template = self.env.ref('helpdesk.ticket_closure_team_email', raise_if_not_found=False)
        if not template:
            template = self.env['mail.template'].create({
                'name': "Helpdesk: Notification d'assignation de ticket",
                'model_id': self.env['ir.model']._get('helpdesk.ticket').id,
                'subject': '{{ object.company_id.name }} - Ticket #{{ object.id }} Assigné',
                'email_from': '{{ user.email_formatted }}',
                'email_to': '{{ %s }}' % team_id.email,
                #'lang': '{{ %s }}' % user_id.partner_id.lang,
                'auto_delete': True,
                'body_html': '''
                    <div style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; font-size: 13px;">
                            Bonjour Équipe %s ,<br/><br/>
                            le ticket de référence %s vous a été assigné.<br/><br/>
                        </p>
                    </div>
                ''' % (team_id.name, self.name)
            })

            # Contexte pour l'envoi de l'email
        email_ctx = {
            'default_model': 'helpdesk.ticket',
            'default_res_id': self.id,
            'default_use_template': bool(template),
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'mark_so_as_sent': True,
            'custom_layout': 'mail.mail_notification_light',
        }

        return template.with_context(email_ctx).send_mail(self.id, force_send=True)

    def action_solved_ticket(self):
        """
        Action de clôture du ticket avec validation des champs obligatoires
        et envoi d'email de clôture.
        """
        self.ensure_one()

        closed_stage = self.env['helpdesk.stage'].search([
            ('is_solved', '=', True),
            ('team_ids', 'in', self.team_id.id)
        ], limit=1)

        values = {
            'stage_id': closed_stage.id,
            'resolution_date': fields.Datetime.now(),
        }
        # Mise à jour du ticket
        self.write(values)

    def action_return_ticket(self):
        """
        Action de clôture du ticket avec validation des champs obligatoires
        et envoi d'email de clôture.
        """
        self.ensure_one()

        closed_stage = self.env['helpdesk.stage'].search([
            ('is_returned', '=', True),
            ('team_ids', 'in', self.team_id.id)
        ], limit=1)

        values = {
            'stage_id': closed_stage.id,
        }
        # Mise à jour du ticket
        self.write(values)

    def action_cancel_ticket(self):
        """
        Action de clôture du ticket avec validation des champs obligatoires
        et envoi d'email de clôture.
        """
        self.ensure_one()

        closed_stage = self.env['helpdesk.stage'].search([
            ('is_cancel', '=', True),
            ('team_ids', 'in', self.team_id.id)
        ], limit=1)

        values = {
            'stage_id': closed_stage.id,
        }
        # Mise à jour du ticket
        self.write(values)


    def action_close_ticket(self):
        """
        Action de clôture du ticket avec validation des champs obligatoires
        et envoi d'email de clôture.
        """
        self.ensure_one()

        # Vérification des champs obligatoires pour la clôture
        mandatory_fields = {
            'rootcause_id': _('Catégorie Cause racine'),
            'rootcause': _('Cause racine'),
            'resolution_details': _('Détails de la résolution'),
            'gravity': _('Gravité'),
            'impact': _('Impact'),
        }

        missing_fields = []
        for field, label in mandatory_fields.items():
            if not self[field]:
                missing_fields.append(label)

        if missing_fields:
            raise ValidationError(_(
                'Veuillez remplir les champs obligatoires suivants avant de clôturer le ticket :\n'
                '%s'
            ) % '\n'.join(f'- {field}' for field in missing_fields))

        # Recherche du stage "Clôturé"
        closed_stage = self.env['helpdesk.stage'].search([
            ('is_close', '=', True),
            ('team_ids', 'in', self.team_id.id)
        ], limit=1)

        if not closed_stage:
            raise ValidationError(_("Aucun stage de clôture n'a été trouvé pour cette équipe."))

        values = {
            'stage_id': closed_stage.id,
            'resolution_date': fields.Datetime.now(),
        }

        # Mise à jour du ticket
        self.write(values)

        # Envoi des notifications
        try:
            # Email au client
            self._send_closure_email()

            # Note dans le chatter
            self.message_post(
                body=_("""
                    Ticket clôturé avec succès.<br/>
                    <strong>Cause racine :</strong> %s<br/>
                    <strong>Résolution :</strong> %s<br/>
                    <strong>Email de notification envoyé au client.</strong>
                """) % (
                    self.rootcause_id.name,
                    self.resolution_details
                ),
                message_type='notification'
            )
        except Exception as e:
            # Log l'erreur mais ne bloque pas la clôture
            _logger.error("Erreur lors de l'envoi des notifications: %s", str(e))
            # Informer l'utilisateur de l'erreur d'envoi
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Attention'),
                    'message': _("Le ticket a été clôturé mais une erreur est survenue lors de l'envoi des notifications."),                                                                                                         'type': 'warning',
                    'sticky': True,
                    }
                }

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Succès'),
                'message': _('Le ticket a été clôturé et le client a été notifié.'),
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def create(self, vals):
        company = self.env.company
        ir_sequence = self.env['ir.sequence'].sudo().with_company(company.id)
        sequence_code = f'helpdesk.ticket.{company.id}'
        sequence = ir_sequence.sudo().search([('code', '=', sequence_code), ('company_id', '=', company.id)], limit=1)
        # SAV-Domaine-Année-xxxxxx
        domaine_id = vals.get('domaine_id', False)
        domaine_id = self.env['domaine.business'].browse(domaine_id) if domaine_id else False
        if not sequence:
            sequence = self.env['ir.sequence'].sudo().create({
                'name': f'Sequence helpdesk.ticket pour {company.name}',
                'code': sequence_code,
                'prefix': f'SAV-{domaine_id.code}-%(range_year)s-',
                'padding': 5,
                'number_next': 1,
                'number_increment': 1,
                'use_date_range': True,
                'company_id': company.id,
            })
        vals['name'] = sequence.next_by_code(sequence_code) or _('New')
        return super(HelpdeskTicket, self).create(vals)




# class SaleOrderLine(models.Model):
#     _inherit = "sale.order.line"
#
#     # order_id.is_subscription
#     order_id = fields.Many2one('sale.order', string="Order", domain="[('is_subscription', '=', order_id.is_subscription)]")