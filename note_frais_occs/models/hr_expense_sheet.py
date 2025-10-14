# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context


class HrExpenseLine(models.Model):
    _name = "hr.expense.line"

    name = fields.Char("Désignation")
    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    montant = fields.Float("Montant", currency_field='currency_id')
    hr_expense_id = fields.Many2one("hr.expense")
    prix_unitaire = fields.Float("Coût unitaire")
    nbre = fields.Float("Nbre", default=1)
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity")


class HrExpenseRefuseLine(models.Model):
    _name = "hr.expense.refuse.line"

    date = fields.Datetime("Date")
    user_id = fields.Many2one("res.users", "Utilisateur")
    reason = fields.Char(string='Raison')
    expense_sheet_id = fields.Many2one("hr.expense.sheet")


class HrExpenseSheetLine(models.Model):
    _name = "hr.expense_sheet.line"

    name = fields.Char("Désignation")
    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    hr_expense_id = fields.Many2one("hr.expense")
    hr_expense_sheet_id = fields.Many2one("hr.expense.sheet")
    prix_unitaire = fields.Float("Coût unitaire")
    nbre = fields.Float("Nbre", default=1)
    montant = fields.Float("Montant")
    montant_depense = fields.Float("Montant dépensé")
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity")


class HrExpenseSheet(models.Model):
    _inherit = "hr.expense.sheet"

    @api.model
    def _default_employee_id(self):
        return self.env.user.employee_id

    ref = fields.Char("Référence", default="Nouveau")
    journal_ndf_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Caisse")
    lines_ids = fields.One2many("hr.expense_sheet.line", "hr_expense_sheet_id", "Ligne NDF")
    historique_validation_ids = fields.One2many("historique.validation", "expense_sheet_id", "Ligne NDF")
    is_mission = fields.Selection([
        ('yes', 'Oui'),
        ('no', "Non"),
    ], "Est une mission", default="no")
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Initiateur",
        required=True,
        readonly=True,
        default=_default_employee_id,
        domain=[('filter_for_expense', '=', True)],
        check_company=True,
        tracking=True,
    )
    beneficiaire_id = fields.Many2one(comodel_name='hr.employee', string="Bénéficiaire")
    user_id = fields.Many2one(
        comodel_name='res.users',
        string="Manager",
        #compute='_compute_from_employee_id', store=True, readonly=True,
        #domain=lambda self: [('groups_id', 'in', self.env.ref('hr_expense.group_hr_expense_team_approver').id)],
        #copy=False,
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'À soumettre'),
            ('submit', 'Senior manager'),
            ('approve', 'Contrôleur'),
            ('d_opp', 'Directeur des opérations'),
            ('treso', "Trésorerie => Décaissement"),
            ('treso_no_avance', "Trésorerie => Décaissement"),
            ('compta', "Comptabilité"),
            ('compta_no_avance', "Comptabilité"),
            ('compta_no_avance_paiement', "Sortie de caisse enregistrée"),
            ('av_regul', 'En attente de régularisation'),
            ('is_remboursement_equal', 'Avance à régulariser'),
            ('is_remboursement_greater', 'Moins perçu'),
            ('is_remboursement_small', 'Trôp perçu'),
            ('trop_percu', 'Trôp perçu => Montant à retourner'),
            ('moins_percu', 'Moins perçu => Montant à rembourser'),
            ('piece_trop_moins_percu', 'Comptabilisé'),
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
            ('refused', 'Refusée'),
            ('cancel', 'Annulé')
        ],
        string="Status",
        compute='_compute_state', store=True, readonly=True,
        index=True,
        required=True,
        default='draft',
        tracking=True,
        copy=False,
    )
    approval_state = fields.Selection(
        selection=[
            ('draft', 'À soumettre'),
            ('submit', 'Senior manager'),
            ('approve', 'Contrôleur'),
            ('d_opp', 'Directeur des opérations'),
            ('treso', "Trésorerie => Décaissement"),
            ('treso_no_avance', "Trésorerie => Décaissement"),
            ('compta', "Comptabilité"),
            ('compta_no_avance', "Comptabilité"),
            ('compta_no_avance_paiement', "Sortie de caisse enregistrée"),
            ('av_regul', 'En attente de régularisation'),
            ('is_remboursement_equal', 'Avance à régulariser'),
            ('is_remboursement_greater', 'Moins perçu'),
            ('is_remboursement_small', 'Trôp perçu'),
            ('trop_percu', 'Trôp perçu => Avance à régulariser'),
            ('moins_percu', 'Moins perçu => Avance à régulariser'),
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
            ('refused', 'Refusée'),
            ('cancel', 'Annulé')
        ],
        copy=False,
    )
    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement'),
        ('remboursement_avance', "Avance"),
    ], "Type note de frais")
    remboursement = fields.Monetary("Montant réel depensé", currency_field='company_currency_id', tracking=True)
    is_remboursement_greater = fields.Boolean(default=False)
    diff_remboursement = fields.Monetary("Différence", currency_field='company_currency_id', store=True, compute="_get_diff_remboursement")
    attachment_ids = fields.Many2many('ir.attachment', 'hr_expense_sheet_attachment_rel',
                                       'hr_expense_sheet_id',
                                       'attachment_id', "Pièce justificatif")
    # account_move_ids2 = fields.One2many(
    #     string="Journal Entries",
    #     comodel_name='account.move', inverse_name='expense_sheet_id2', readonly=True,
    # )
    nb_account_move2 = fields.Integer(string="Number of Journal Entries", compute='_compute_nb_account_move2')
    email_to = fields.Char('Email', help="Email to")
    email_cc = fields.Char('Email', help="Email cc")
    url_link = fields.Char("Link", compute='get_url_direct_link')
    account_move_total = fields.Integer(string='Total', compute="_get_accout_move_count")
    account_move_total2 = fields.Integer(string='Total', compute="_get_accout_move_count")
    expense_refuse_ids = fields.One2many("hr.expense.refuse.line", "expense_sheet_id", "Ligne de refus")
    reason_refus = fields.Boolean()
    total_indemnite = fields.Monetary("Total indemnité", compute="_get_total_indemnite", store=True)
    #flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    #check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    #final_state = fields.Boolean(string="État Final", default=False)

    # Moteur de Workfow
    # def _get_workflow_validation(self):
    #     wrkflw_obj = self.env['workflow.model']
    #     for res in self:
    #         workflow = wrkflw_obj.search([('model_name', '=', self._name), ('active', '=', True)])
    #         res.flow_id = workflow
    #
    # def _check_validation(self):
    #     for res in self:
    #         _logger.warning(res.state)
    #         res.check_validation = True
    #         transition = res.flow_id.get_transition(res.flow_id, res.state)
    #         if transition:
    #             # Vérifier les groupes de l'utilisateur
    #             user_groups_ids = self.env.user.groups_id.ids
    #             if transition.allowed_groups and not any(
    #                     group.id in user_groups_ids for group in transition.allowed_groups):
    #                 res.check_validation = False
    #
    # def submit_to_validate(self):
    #     for res in self:
    #         _logger.warning(res.state)
    #         transition = res.flow_id.get_transition(res.flow_id, res.state)
    #         if transition:
    #             res.state = transition.to_state.code
    #             res.final_state =  transition.to_state.is_final
    #             if transition.send_email:
    #                 for template in transition.mail_template_ids:
    #                     res._manage_notification(template)
    #         else:
    #             raise ValidationError("Aucune transition disponible")

    # @api.model
    # def action_open_dynamic_ndf_view(self):
    #     user = self.env.user
    #     action = None
    #     domains = []
    #     # Senior manager
    #     if user.has_group('note_frais_occs.group_senior_manager'):
    #         action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais')
    #         #action['domain'] = [('state', '=', 'submit'), ('user_id', '=', self.env.uid)]
    #         domains.append([('state', '=', 'submit'), ('user_id', '=', self.env.uid)])
    #     # Contrôleur de gestion
    #     if user.has_group('note_frais_occs.group_controleur_gestion'):
    #         action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais')
    #         #action['domain'] = [('state', '=', 'approve')]
    #         domains.append([('state', '=', 'approve')])
    #     # Directeur des opérations
    #     if user.has_group('note_frais_occs.group_directeur_operations'):
    #         action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais')
    #         #action['domain'] = [('state', '=', 'd_opp')]
    #         domains.append([('state', '=', 'd_opp')])
    #     # Trésorier
    #     if user.has_group('note_frais_occs.group_tresorier'):
    #         action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais')
    #         #action['domain'] = [('state', 'in', ['treso', 'treso_no_avance', 'treso_no_avance',
    #         'is_remboursement_equal','treso_trop_percu', 'treso_moins_percu'])]
    #         domains.append([('state', 'in', ['treso', 'treso_no_avance', 'treso_no_avance', 'is_remboursement_equal', 'treso_trop_percu', 'treso_moins_percu'])])
    #     # Comptable
    #     if user.has_group('note_frais_occs.group_comptable'):
    #         action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais')
    #         #action['domain'] = [('state', 'in', ['compta_no_avance', 'compta_no_avance_paiement', 'trop_percu', 'compta'])]
    #         domains.append([('state', 'in', ['compta_no_avance', 'compta_no_avance_paiement', 'trop_percu', 'compta'])])
    #     """else:
    #         action = self.env.ref('module_name.action_default')"""
    #     """if domains:
    #         if len(domains) == 1:
    #             action['domain'] = domains[0]
    #         else:
    #             # Ajouter les opérateurs OR
    #             combined_domain = ['|'] * (len(domains) - 1)
    #             for domain in domains:
    #                 combined_domain.extend(domain)
    #             action['domain'] = combined_domain
    #     action['domain'] = domains[0]"""
    #     raise ValidationError(_("Aucune transition disponible %s") % domains)
    #     return action.read()[0]

    # @api.model
    # def action_open_dynamic_ndf_view(self):
    #     """Ouvre dynamiquement la vue en cumulant tous les états selon les groupes de l'utilisateur."""
    #     user = self.env.user
    #     action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais').sudo().read()[0]
    #
    #     # --- Table de correspondance groupe -> états ---
    #     group_state_map = {
    #         'note_frais_occs.group_senior_manager': ['submit'],
    #         'note_frais_occs.group_controleur_gestion': ['approve'],
    #         'note_frais_occs.group_directeur_operations': ['d_opp'],
    #         'note_frais_occs.group_tresorier': [
    #             'treso', 'treso_no_avance', 'is_remboursement_equal',
    #             'treso_trop_percu', 'treso_moins_percu'
    #         ]
    #         ,
    #         'note_frais_occs.group_comptable': [
    #             'compta_no_avance', 'compta_no_avance_paiement',
    #             'trop_percu', 'compta'
    #         ],
    #     }
    #
    #     # --- Fusionner tous les états des groupes de l'utilisateur ---
    #     states = []
    #     for group_xml_id, group_states in group_state_map.items():
    #         if user.has_group(group_xml_id):
    #             states.extend(group_states)
    #
    #     # --- Construire le domaine final ---
    #     if states:
    #         domain = [('state', 'in', list(set(states)))]  # supprime les doublons
    #         # Pour Senior Manager, ajouter filtre sur son propre user_id
    #         if user.has_group('note_frais_occs.group_senior_manager'):
    #             domain.append(('user_id', '=', user.id))
    #         action['domain'] = domain
    #     else:
    #         # Aucun groupe → voir seulement ses propres notes
    #         action['domain'] = [('user_id', '=', user.id)]
    #
    #     return action

    # @api.model
    # def action_open_dynamic_ndf_view(self):
    #     """Ouvre dynamiquement la vue en cumulant tous les états selon tous les groupes."""
    #     user = self.env.user
    #     action = self.env.ref('note_frais_occs.action_voir_ses_notes_frais').sudo().read()[0]
    #
    #     # --- Table groupe -> états ---
    #     group_state_map = {
    #         'note_frais_occs.group_senior_manager': ['submit'],
    #         'note_frais_occs.group_controleur_gestion': ['approve'],
    #         'note_frais_occs.group_directeur_operations': ['d_opp'],
    #         'note_frais_occs.group_tresorier': [
    #             'treso', 'treso_no_avance', 'is_remboursement_equal',
    #             'treso_trop_percu', 'treso_moins_percu'
    #         ],
    #         'note_frais_occs.group_comptable': [
    #             'compta_no_avance', 'compta_no_avance_paiement',
    #             'trop_percu', 'compta'
    #         ],
    #     }
    #
    #     # --- Cumuler tous les états des groupes de l'utilisateur ---
    #     all_states = []
    #     senior_manager_applies = False
    #     for group_xml_id, states in group_state_map.items():
    #         if user.has_group(group_xml_id):
    #             all_states.extend(states)
    #             if group_xml_id == 'note_frais_occs.group_senior_manager':
    #                 senior_manager_applies = True
    #
    #     all_states = list(set(all_states))  # supprimer doublons
    #
    #     # --- Construire le domaine final ---
    #     if all_states:
    #         domain = [('state', 'in', all_states)]
    #         # Si Senior Manager, appliquer user_id seulement pour les états "submit"
    #         if senior_manager_applies:
    #             domain = ['|', ('state', 'in', [s for s in all_states if s != 'submit']),
    #                       '&', ('state', '=', 'submit'), ('user_id', '=', user.id)]
    #         action['domain'] = domain
    #     else:
    #         # Aucun groupe → seulement ses propres notes
    #         action['domain'] = [('user_id', '=', user.id)]
    #
    #     return action

    @api.model
    def action_open_dynamic_ndf_view(self):
        user = self.env.user
        domain_parts = []  # on construira plusieurs domaines à combiner avec OR

        # Senior Manager → voit seulement ses propres notes en 'submit'
        if user.has_group('note_frais_occs.group_senior_manager'):
            domain_parts.append(['&', ('state', '=', 'submit'), ('user_id', '=', user.id)])

        # Contrôleur de gestion → voit tout ce qui est en 'approve'
        if user.has_group('note_frais_occs.group_controleur_gestion'):
            domain_parts.append([('state', '=', 'approve')])

        # Directeur des opérations → voit 'd_opp'
        if user.has_group('note_frais_occs.group_directeur_operations'):
            domain_parts.append([('state', '=', 'd_opp')])

        # Trésorier → voit plusieurs états
        if user.has_group('note_frais_occs.group_tresorier'):
            domain_parts.append([
                ('state', 'in', [
                    'treso', 'treso_no_avance', 'is_remboursement_equal',
                    'treso_trop_percu', 'treso_moins_percu'
                ])
            ])

        # Comptable → voit les états comptables
        if user.has_group('note_frais_occs.group_comptable'):
            domain_parts.append([
                ('state', 'in', [
                    'compta_no_avance', 'compta_no_avance_paiement',
                    'trop_percu', 'compta'
                ])
            ])

        # Combiner tous les domaines avec un OU logique
        if domain_parts:
            from odoo.osv.expression import OR
            domain = OR(domain_parts)
        else:
            # Aucun groupe spécifique : il ne voit que ses propres notes
            domain = [('user_id', '=', user.id)]

        return {
            'type': 'ir.actions.act_window',
            'name': 'Notes de frais à valider',
            'res_model': 'hr.expense.sheet',
            'view_mode': 'tree,form',
            'domain': domain,
            'context': {'create': False},
        }

    @api.depends('lines_ids.montant')
    def _get_total_indemnite(self):
        for rec in self:
            rec.total_indemnite = sum(line.montant for line in rec.lines_ids)
            if rec.is_mission == 'yes':
                rec.remboursement = sum(line.montant_depense for line in rec.lines_ids)

    @api.depends('employee_id', 'employee_id.department_id')
    def _compute_from_employee_id(self):
        for sheet in self:
            sheet.department_id = sheet.employee_id.department_id
            #sheet.user_id = sheet.employee_id.expense_manager_id or sheet.employee_id.parent_id.user_id

    def _get_accout_move_count(self):
        for rec in self:
            move_ids = self.env['account.bank.statement.line'].search([('hr_expense_sheet_id', '=', rec.id)])
            move_ids2 = self.env['account.bank.statement.line'].search([('hr_expense_sheet_id2', '=', rec.id)])
            rec.account_move_total = len(move_ids)
            rec.account_move_total2 = len(move_ids2)

    def send_notification(self, email_id, res_id, context=None):
        template_id = self.env['ir.model.data'].check_object_reference('note_frais_occs', email_id)
        try:
            mail_templ = self.env['mail.template'].browse(template_id[1])
            mail_templ.send_mail(res_id=res_id, force_send=True)
            return True
        except:
            return False

    @api.model
    def get_url_direct_link(self):
        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
        action = self.env.ref('hr_expense.hr_expense_actions_my_all')
        menu = self.env.ref('hr_expense.menu_hr_expense_my_expenses_all')
        base_url += '/web#id=%d&view_type=form&model=%s' % (self.id, self._name)
        print(base_url)
        if base_url:
            # self.url_link = base_url
            self.write({'url_link': base_url})
            return base_url
        else:
            self.write({'url_link': '#'})
            return '#'

    # @api.depends('account_move_ids', 'payment_state', 'approval_state', 'remboursement')
    # def _compute_state(self):
    #     for sheet in self:
    #         #reasons = _("You cannot approve %s ")
    #         #raise UserError(reasons)
    #         if sheet.type_nv == 'remboursement_avance':
    #             if sheet.payment_state != 'not_paid' and not sheet.remboursement:
    #                 sheet.state = 'av_regul'
    #
    #             elif sheet.account_move_ids and not sheet.remboursement:
    #                 sheet.state = 'post'
    #             elif sheet.approval_state:
    #                 sheet.state = sheet.approval_state
    #             elif sheet.state == 'piece_trop_moins_percu':
    #                 if sheet.remboursement < sheet.total_amount:
    #                     sheet.state = 'treso_trop_percu'
    #                 if sheet.remboursement > sheet.total_amount:
    #                     sheet.state = 'treso_moins_percu'
    #             else:
    #                 sheet.state = 'draft'
    #         if sheet.type_nv == 'remboursement_no_avance':
    #             if sheet.payment_state != 'not_paid':
    #                 sheet.state = 'compta_no_avance_paiement'
    #             #if sheet.account_move_ids:
    #             #    sheet.state = 'post'
    #             elif sheet.approval_state:
    #                 sheet.state = sheet.approval_state
    #             else:
    #                 sheet.state = 'draft'

    def action_refus_sheet(self):
        self.get_url_direct_link()
        self.send_notification('email_action_refus_sheet', self.id, self.env.context)
        self.state = 'refused'
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'refused',
            'expense_sheet_id': self.id,
        })


    def _do_submit(self):
        self.write({'approval_state': 'submit'})
        #self.sudo().activity_update()

    def test(self):
        #self.write({'approval_state': 'compta_no_avance_paiement'})
        #self.write({'state': 'compta'})
        self.write({'state': 'is_remboursement_small'})

    """ 
    Initiateur : Soumettre au senior manager
    """
    def action_submit_sheet(self):
        #self._do_submit()
        notif = []
        group_id = self.env.ref('note_frais_occs.group_senior_manager').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_submit_sheet', self.id, self.env.context)
        self.write({'state': 'submit'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'submit',
            'expense_sheet_id': self.id,
        })

    """
    Senior manager : Approuver "Soumettre au contrôleur"
    """
    def action_approve_expense_sheets(self):
        self._check_can_approve()
        self._validate_analytic_distribution()
        duplicates = self.expense_line_ids.duplicate_expense_ids.filtered(lambda exp: exp.state in {'approved', 'done'})
        if duplicates:
            action = self.env["ir.actions.act_window"]._for_xml_id('hr_expense.hr_expense_approve_duplicate_action')
            action['context'] = {'default_sheet_ids': self.ids, 'default_expense_ids': duplicates.ids}
            return action
        notif = []
        group_id = self.env.ref('note_frais_occs.group_controleur_gestion').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_approve_expense_sheets', self.id, self.env.context)
        #self._do_approve()
        self.state = 'approve'
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'approve',
            'expense_sheet_id': self.id,
        })

    def _do_approve(self):
        for sheet in self.filtered(lambda s: s.state in {'submit', 'draft'}):
            sheet.write({
                'approval_state': 'approve',
                'user_id': sheet.user_id.id or self.env.user.id,
                'approval_date': fields.Date.context_today(sheet),
            })
        #self.activity_update()

    def _do_reset_approval(self):
        self.sudo().write({'approval_state': False})
        #self.activity_update()

    def _do_refuse(self, reason):
        self.write({'state': 'cancel'})
        subtype_id = self.env['ir.model.data']._xmlid_to_res_id('mail.mt_comment')
        for sheet in self:
            sheet.message_post_with_source(
                'hr_expense.hr_expense_template_refuse_reason',
                subtype_id=subtype_id,
                render_values={'reason': reason, 'name': sheet.name},
            )
        #self.activity_update()

    # Contrôleur de gestion ⇒ Directeur des opérations
    def action_controleur_approve_sheets(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_directeur_operations').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_controleur_approve_sheets', self.id, self.env.context)
        self.write({'state': 'd_opp'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'd_opp',
            'expense_sheet_id': self.id,
        })

    # Directeur des opérations ⇒ Trésorier ou Comptable
    def action_dopp_approve_sheets(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_comptable').id if self.remboursement else self.env.ref('note_frais_occs.group_tresorier').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
        if self.type_nv == 'remboursement_avance':
            if self.remboursement:
                self.write({'state': 'compta'})
                self.get_url_direct_link()
                self.send_notification('email_action_dopp_approve_sheets_comptable', self.id, self.env.context)
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'compta',
                    'expense_sheet_id': self.id,
                })
            else:
                self.write({'state': 'treso'})
                self.get_url_direct_link()
                self.send_notification('email_action_dopp_approve_sheets_treso', self.id, self.env.context)
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'treso',
                    'expense_sheet_id': self.id,
                })
        if self.type_nv == 'remboursement_no_avance':
            self.write({'state': 'compta_no_avance'})
            self.get_url_direct_link()
            self.send_notification('email_action_dopp_approve_sheets_comptable', self.id, self.env.context)
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'compta_no_avance',
                'expense_sheet_id': self.id,
            })

    # Comptable ⇒ Soumettre à la trésorie pour décaissement
    def action_compta_to_treso(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_tresorier').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
        self.write({'state': 'treso_no_avance'})
        self.get_url_direct_link()
        self.send_notification('email_action_compta_to_treso', self.id, self.env.context)
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'treso_no_avance',
            'expense_sheet_id': self.id,
        })

    # Soumettre à l'assistante pour clôture
    def action_done(self):
        #self._check_info_remboursement()
        self.write({'state': 'done'})
        self.get_url_direct_link()
        self.send_notification('email_action_treso_decaissement_ok', self.id, self.env.context)
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'done',
            'expense_sheet_id': self.id,
        })

    # Assistante ⇒ soumission pour validation : Si Remboursement < Avance
    def action_assistante_to_compta(self):
        for rec in self:
            rec._check_info_remboursement()
            if rec.state == 'is_remboursement_small':
                notif = []
                group_id = self.env.ref('note_frais_occs.group_comptable').id
                if group_id:
                    group = self.env['res.groups'].browse(group_id)
                    if group:
                        if group.users:
                            for user in group.users:
                                if user.email:
                                    notif.append(user.email)
                if notif:
                    joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                    self.write({'email_to': joined_emails})
                self.get_url_direct_link()
                self.send_notification('email_action_assistante_sheet_trop_percu', self.id, self.env.context)
                rec.state = 'trop_percu'
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'trop_percu',
                    'expense_sheet_id': self.id,
                })
            if rec.state == 'is_remboursement_greater':
                notif = []
                group_id = self.env.ref('note_frais_occs.group_comptable').id
                if group_id:
                    group = self.env['res.groups'].browse(group_id)
                    if group:
                        if group.users:
                            for user in group.users:
                                if user.email:
                                    notif.append(user.email)
                if notif:
                    joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                    self.write({'email_to': joined_emails})
                self.get_url_direct_link()
                self.send_notification('email_action_assistante_sheet_moins_percu', self.id, self.env.context)
                rec.state = 'moins_percu'
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'moins_percu',
                    'expense_sheet_id': self.id,
                })

    def account_move_list(self):
        self.ensure_one()
        return self.env['account.bank.statement.line']._action_open_bank_reconciliation_widget(
            extra_domain=[('hr_expense_sheet_id', '=', self.id)],
            default_context={
                'search_default_journal_id': self.journal_ndf_id.id,
                'default_journal_id': self.journal_ndf_id.id
            },
        )

    def account_move_list2(self):
        self.ensure_one()
        return self.env['account.bank.statement.line']._action_open_bank_reconciliation_widget(
            extra_domain=[('hr_expense_sheet_id2', '=', self.id)],
            default_context={
                'search_default_journal_id': self.journal_ndf_id.id,
                'default_journal_id': self.journal_ndf_id.id
            },
        )

    # Comptable ⇒ enregistrement paiement trop perçu
    def action_register_trop_percu(self):
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Trop perçu {rec.employee_id.name}: {expense_name}'
            diff = rec.total_amount - rec.remboursement
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': diff,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id': rec.id
            }
            # Création de la pièce du trop perçu
            rec.env['account.bank.statement.line'].create(data)

            notif = []
            group_id = rec.env.ref('note_frais_occs.group_tresorier').id
            if group_id:
                group = rec.env['res.groups'].browse(group_id)
                if group:
                    if group.users:
                        for user in group.users:
                            if user.email:
                                notif.append(user.email)
            if notif:
                joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                rec.write({'email_to': joined_emails})
            rec.get_url_direct_link()
            rec.send_notification('email_action_notifier_tresorier_trop_percu', rec.id, rec.env.context)
            rec.write({'state': 'treso_trop_percu'})
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'treso_trop_percu',
                'expense_sheet_id': self.id,
            })

    # Comptable ⇒ enregistrement paiement moins perçu
    def action_register_moins_percu(self):
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal de caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Moins perçu {rec.employee_id.name}: {expense_name}'
            diff = rec.remboursement - rec.total_amount
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': diff,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id': rec.id
            }
            # Création de la pièce du moins perçu
            rec.env['account.bank.statement.line'].create(data)
            notif = []
            group_id = rec.env.ref('note_frais_occs.group_tresorier').id
            if group_id:
                group = rec.env['res.groups'].browse(group_id)
                if group:
                    if group.users:
                        for user in group.users:
                            if user.email:
                                notif.append(user.email)
            if notif:
                joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                rec.write({'email_to': joined_emails})
            rec.get_url_direct_link()
            rec.send_notification('email_action_notifier_tresorier_moins_percu', rec.id, rec.env.context)
            rec.write({'state': 'treso_moins_percu'})
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'treso_moins_percu',
                'expense_sheet_id': self.id,
            })

    # Assistante ⇒ soumission pour validation : Si Remboursement > Avance
    def action_assistante_senior_manager(self):
        self._check_info_remboursement()
        notif = []
        group_id = self.env.ref('note_frais_occs.group_senior_manager').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_submit_sheet', self.id, self.env.context)
        self.write({'state': 'submit'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'submit',
            'expense_sheet_id': self.id,
        })


    @api.depends("remboursement")
    @api.onchange("remboursement")
    def _get_diff_remboursement(self):
        for rec in self:
            if rec.remboursement:
                if rec.remboursement > rec.total_amount:
                    rec.is_remboursement_greater = True
                    self.write({'state': 'is_remboursement_greater'})
                    rec.state = 'is_remboursement_greater'
                if rec.remboursement < rec.total_amount:
                    rec.state = 'is_remboursement_small'
                rec.diff_remboursement = rec.total_amount - rec.remboursement
                if rec.remboursement == rec.total_amount:
                    self.write({'state': 'is_remboursement_equal'})
            else:
                rec.diff_remboursement = 0
                rec.is_remboursement_greater = False

    def _check_can_create_move(self):
        """if any(sheet.state != 'approve' for sheet in self):
            raise UserError(_("You can only generate accounting entry for approved expense(s)."))"""

        if any(not sheet.journal_id for sheet in self):
            raise UserError(_("Specify expense journal to generate accounting entries."))

        missing_email_employees = self.filtered(lambda sheet: not sheet.employee_id.work_email).employee_id
        if missing_email_employees:
            action = self.env['ir.actions.actions']._for_xml_id('hr.open_view_employee_tree')
            action['domain'] = [('id', 'in', missing_email_employees.ids)]
            raise RedirectWarning(_("The work email of some employees is missing. Please add it on the employee form"),
                                  action, _("Show missing work email employees"))


    def _check_info_remboursement(self):
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            #('type', '=', 'binary')
        ])
        if not attachments:
            raise ValidationError(_("Veuillez joindre une pièce justificative !"))

    def action_move_create(self):
        #self._check_info_remboursement()
        #raise ValidationError(_("Veuillez joindre une pièce justificative !"))
        #self._check_can_create_move()
        #self._do_create_moves()
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Sortie de caisse {rec.employee_id.name}: {expense_name}'
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': - rec.total_amount,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id2': rec.id
            }
            # Création de la pièce du moins perçu
            rec.env['account.bank.statement.line'].create(data)
            if rec.type_nv == 'remboursement_avance':
                if not rec.remboursement:
                    rec.state = 'av_regul'
                    self.env['historique.validation'].create({
                        'date_validation': fields.Datetime.now(),
                        'user_id': self.env.user.id,
                        'state': 'av_regul',
                        'expense_sheet_id': self.id,
                    })
            else:
                rec.write({'state': 'compta_no_avance_paiement'})
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'compta_no_avance_paiement',
                    'expense_sheet_id': self.id,
                })

    def create_piece(self, diff, move_type, journal_id, account_id, name):
        mv_list = []
        for line in self.expense_line_ids:
            ml_data = {
                'name': name,
                'account_id': account_id,
                'quantity': 1,
                'price_unit': diff,
                'product_id': line.product_id.id,
                'product_uom_id': line.product_uom_id.id,
                #'analytic_distribution': self.expense_line_ids.mapped('analytic_distribution'),
                'expense_id': line.id,
                'partner_id': self.employee_id.sudo().work_contact_id.id,
                'tax_ids': [],
            }
            mv_list.append(ml_data)

        data = {
            'name': '/',
            'date': self.accounting_date or max(self.expense_line_ids.mapped('date')) or fields.Date.context_today(self),
            'expense_sheet_id2': self.id,
            'invoice_date': self.accounting_date or fields.Date.context_today(self),
            'journal_id': journal_id,
            'ref': f'Trop perçu {self.name} {self.employee_id.name}',
            'move_type': move_type,
            'partner_id': self.employee_id.sudo().work_contact_id.id,
            'currency_id': self.currency_id.id,
            'invoice_line_ids': [Command.create(data) for data in mv_list],
        }
        move = self.env['account.move'].sudo().create(data)
        #move.action_post()
        return move

    @api.model_create_multi
    def create(self, vals_list):
        context = clean_context(self.env.context)
        context.update({
            'mail_create_nosubscribe': True,
            'mail_auto_subscribe_no_notify': True,
        })
        sheets = super(HrExpenseSheet, self.with_context(context)).create(vals_list)
        #sheets.activity_update()
        return sheets


    def activity_update(self):
        reports_requiring_feedback = self.env['hr.expense.sheet']
        reports_activity_unlink = self.env['hr.expense.sheet']
        for expense_report in self:
            if expense_report.state == 'submit':
                expense_report.activity_schedule(
                    'hr_expense.mail_act_expense_approval',
                    user_id=expense_report.sudo()._get_responsible_for_approval().id or self.env.user.id)
            elif expense_report.state == 'approve':
                reports_requiring_feedback |= expense_report
            elif expense_report.state in {'draft', 'cancel'}:
                print('here !!')
                reports_activity_unlink |= expense_report
        if reports_requiring_feedback:
            reports_requiring_feedback.activity_feedback(['hr_expense.mail_act_expense_approval'])
        if reports_activity_unlink:
            reports_activity_unlink.activity_unlink(['hr_expense.mail_act_expense_approval'])
