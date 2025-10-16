# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import float_round


class IndemnityEmploiCategory(models.Model):
    _name = 'indemnity.emploi.category'

    name = fields.Char("Nom")


class HrExpense(models.Model):
    _inherit = "hr.expense"

    @api.model
    def _default_employee_id(self):
        employee = self.env.user.employee_id
        if not employee and not self.env.user.has_group('hr_expense.group_hr_expense_team_approver'):
            raise ValidationError(_('The current user has no related employee. Please, create one.'))
        return employee

    ref = fields.Char("Référence", default="Nouveau")
    indemnity_id = fields.Many2one("hr.expense.indemnity")
    journal_ndf_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Caisse")
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Initiateur",
        compute='_compute_employee_id', precompute=True, store=True, readonly=False,
        required=True,
        default=_default_employee_id,
        check_company=True,
        domain=[('filter_for_expense', '=', True)],
        tracking=True,
    )
    beneficiaire_id = fields.Many2one(comodel_name='hr.employee', string="Bénéficiaire")
    user_id = fields.Many2one(comodel_name='res.users',string="Manager", compute='_compute_from_beneficiaire_id',
                              store=True, readonly=True, tracking=True)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity", "Emploi")
    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement'),
        ('remboursement_avance', "Avance"),
    ], "Type note de frais", default="remboursement_no_avance")
    type_destination = fields.Selection([
        ('local', "Côte d'ivoire"),
        ('non_local', "Etranger"),
    ], "Type destination", default="local")
    lines_ids = fields.One2many("hr.expense.line", "hr_expense_id", "Ligne NDF")
    total_indemnite = fields.Monetary("Total indemnité", compute="_get_total_indemnite", store=True)
    state = fields.Selection(
        selection=[
            ('draft', 'To Report'),
            ('reported', 'To Submit'),
            ('submitted', 'Submitted'),
            ('approved', 'Contrôleur'),
            ('refused', 'Refused'),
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
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
        ],
        string="Status",
        #compute='_compute_state',
        #store=True,
        #readonly=True,
        #index=True,
        #copy=False,
        default='draft',
    )
    is_mission = fields.Selection([
        ('yes', 'Oui'),
        ('no', "Non"),
    ], "Est une mission", default="no")

    @api.onchange("type_nv")
    def _onchange_type_nv(self):
        if self.type_nv == 'remboursement_no_avance':
            self.payment_mode = 'own_account'
        else:
            self.payment_mode = 'company_account'

    @api.depends('sheet_id', 'sheet_id.account_move_ids', 'sheet_id.state')
    def _compute_state(self):
        for expense in self:
            if not expense.sheet_id:
                expense.state = 'draft'
            elif expense.sheet_id.state == 'draft':
                expense.state = 'reported'
            elif expense.sheet_id.state == 'cancel':
                expense.state = 'refused'
            #elif expense.sheet_id.state in {'approve', 'post'}:
            elif expense.sheet_id.state == 'approve':
                expense.state = 'approved'
            elif expense.sheet_id.state == 'submit':
                 expense.state = 'submitted'
            else:
                #expense.state = 'done'
                expense.state = expense.sheet_id.state

    @api.depends('beneficiaire_id')
    @api.onchange('beneficiaire_id')
    def _compute_from_beneficiaire_id(self):
        for sheet in self:
            sheet.user_id = sheet.beneficiaire_id.expense_manager_id or sheet.beneficiaire_id.parent_id.user_id

    @api.depends('lines_ids.montant')
    def _get_total_indemnite(self):
        for rec in self:
            rec.total_indemnite = sum(line.montant for line in rec.lines_ids)


    @api.depends("hr_expense_indemnity_id")
    @api.onchange("hr_expense_indemnity_id")
    def _get_lines_ids(self):
        for rec in self:
            if rec.hr_expense_indemnity_id:
                lines_ids = rec.hr_expense_indemnity_id.mapped("lines_ids")
                if lines_ids:
                    if not rec.lines_ids:
                        for line in lines_ids:
                            rec.lines_ids = [(0, 0, {
                                'indemnity_id': line.indemnity_id.id,
                                'montant': line.montant,
                                'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                            })]
                    else:
                        if len(rec.lines_ids) > 0:
                            for line in rec.lines_ids:
                                line.unlink()
                        for line in lines_ids:
                            rec.lines_ids = [(0, 0, {
                                'indemnity_id': line.indemnity_id.id,
                                'montant': line.montant,
                                'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                            })]

    def _get_default_expense_sheet_values(self):
        # If there is an expense with total_amount == 0, it means that expense has not been processed by OCR yet
        expenses_with_amount = self.filtered(lambda expense: not (
            expense.currency_id.is_zero(expense.total_amount_currency)
            or expense.company_currency_id.is_zero(expense.total_amount)
            or not float_round(expense.quantity, precision_rounding=expense.product_uom_id.rounding)
        ))

        if any(expense.state != 'draft' or expense.sheet_id for expense in expenses_with_amount):
            raise UserError(_("You cannot report twice the same line!"))
        if not expenses_with_amount:
            raise UserError(_("You cannot report the expenses without amount!"))
        if len(expenses_with_amount.mapped('employee_id')) != 1:
            raise UserError(_("You cannot report expenses for different employees in the same report."))
        if any(not expense.product_id for expense in expenses_with_amount):
            raise UserError(_("You can not create report without category."))
        if len(self.company_id) != 1:
            raise UserError(_("You cannot report expenses for different companies in the same report."))

        # Check if two reports should be created
        own_expenses = expenses_with_amount.filtered(lambda x: x.payment_mode == 'own_account')
        company_expenses = expenses_with_amount - own_expenses
        create_two_reports = own_expenses and company_expenses

        sheets = (own_expenses, company_expenses) if create_two_reports else (expenses_with_amount,)
        values = []
        for todo in sheets:
            if len(todo) == 1:
                expense_name = todo.name
            else:
                dates = todo.mapped('date')
                min_date = format_date(self.env, min(dates))
                max_date = format_date(self.env, max(dates))
                expense_name = min_date if max_date == min_date else f'{min_date} - {max_date}'

            values.append({
                'company_id': self.company_id.id,
                'employee_id': self[0].employee_id.id,
                'name': expense_name,
                'type_nv': self.type_nv,
                'ref': self.ref,
                'beneficiaire_id': self.beneficiaire_id.id,
                'is_mission': 'yes' if self.lines_ids else 'no',
                'user_id': self.user_id.id,
                'expense_line_ids': [Command.set(todo.ids)],
                'state': 'draft',
            })
        return values

    def action_submit_expenses(self):
        if self.filtered(lambda expense: not expense.is_editable):
            raise UserError(_('You are not authorized to edit this expense.'))
        sheets = self.env['hr.expense.sheet'].create(self._get_default_expense_sheet_values())
        self.create_indemnity_line(sheets)
        return {
            'name': _('New Expense Reports'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'context': self.env.context,
            'views': [[False, "list"], [False, "form"]] if len(sheets) > 1 else [[False, "form"]],
            'domain': [('id', 'in', sheets.ids)],
            'res_id': sheets.id if len(sheets) == 1 else False,
        }

    def create_indemnity_line(self, sheets):
        lines = []
        if self.lines_ids:
            for line in self.lines_ids:
                data_dict = {
                    'indemnity_id': line.indemnity_id.id,
                    'name': line.name,
                    'nbre': line.nbre,
                    'prix_unitaire': line.prix_unitaire,
                    'montant': line.montant,
                    'hr_expense_id': self.id,
                    'hr_expense_sheet_id': sheets.id,
                    'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                    #'payment_mode': 'own_account' if self.type_nv == 'remboursement_no_avance' else 'company_account',
                }
                lines.append(data_dict)
            if lines:
                for d in lines:
                    self.env['hr.expense_sheet.line'].create(d)

    def create(self, vals_list):
        if vals_list.get('ref', 'Nouveau') == 'Nouveau':
            vals_list['ref'] = self.env['ir.sequence'].next_by_code('hr.expense') or 'Nouveau'
        return super().create(vals_list)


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

