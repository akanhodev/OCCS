# -*- coding: utf-8 -*-

from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty

class ResCompany(models.Model):
    _inherit = 'res.company'

    account_id = fields.Many2one("account.account", "Compte trop perçu")
    account_id2 = fields.Many2one("account.account", "Compte moins perçu")
    journal_id = fields.Many2one("account.journal", domain=[('type', '=', 'sale')], string="Journal trop perçu")
    journal_id2 = fields.Many2one("account.journal", domain=[('type', '=', 'purchase')], string="Journal moins perçu")

class HrExpense(models.Model):
    _inherit = "hr.expense"

    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement sans avance'),
        ('remboursement_avance', "Remboursement avance"),
    ], "Type note de frais", default="remboursement_no_avance")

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
                'expense_line_ids': [Command.set(todo.ids)],
                'state': 'draft',
            })
        return values

    def action_submit_expenses(self):
        if self.filtered(lambda expense: not expense.is_editable):
            raise UserError(_('You are not authorized to edit this expense.'))
        sheets = self.env['hr.expense.sheet'].create(self._get_default_expense_sheet_values())
        return {
            'name': _('New Expense Reports'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'context': self.env.context,
            'views': [[False, "list"], [False, "form"]] if len(sheets) > 1 else [[False, "form"]],
            'domain': [('id', 'in', sheets.ids)],
            'res_id': sheets.id if len(sheets) == 1 else False,
        }

class AccountMove(models.Model):
    _inherit = "account.move"

    expense_sheet_id2 = fields.Many2one(comodel_name='hr.expense.sheet', ondelete='set null', copy=False, index='btree_not_null')


class HrExpenseSheet(models.Model):
    _inherit = "hr.expense.sheet"

    state = fields.Selection(
        selection=[
            ('draft', 'À soumettre'),
            ('submit', 'Soumis'),
            ('approve', 'Approuvé'),
            ('d_opp', 'Directeur des opérations'),
            ('treso', "Trésorerie"),
            ('av_regul', 'Avance à régulariser'),
            ('post', 'Publié'),
            ('done', 'Fait'),
            ('cancel', 'Refusée')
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
            ('submit', 'Soumis'),
            ('approve', 'Approuvé'),
            ('d_opp', 'Directeur des opérations'),
            ('treso', "Trésorerie"),
            ('av_regul', 'Avance à régulariser'),
            ('cancel', 'Refused'),
        ],
        copy=False,
    )
    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement sans avance'),
        ('remboursement_avance', "Remboursement avance"),
    ], "Type note de frais")
    remboursement = fields.Monetary("Remboursement", currency_field='company_currency_id', tracking=True)
    is_remboursement_greater = fields.Boolean(default=False)
    diff_remboursement = fields.Monetary("Différence", currency_field='company_currency_id', store=True, compute="_get_diff_remboursement")
    attachment_ids = fields.Many2many('ir.attachment', 'hr_expense_sheet_attachment_rel',
                                       'hr_expense_sheet_id',
                                       'attachment_id', "Pièce justificatif")
    account_move_ids2 = fields.One2many(
        string="Journal Entries",
        comodel_name='account.move', inverse_name='expense_sheet_id2', readonly=True,
    )
    nb_account_move2 = fields.Integer(string="Number of Journal Entries", compute='_compute_nb_account_move2')

    # Contrôleur de gestion ⇒ Directeur des opérations
    def action_controleur_approve_sheets(self):
        self.write({'approval_state': 'd_opp'})

    # Directeur des opérations ⇒ Assistante
    def action_dopp_approve_sheets(self):
        if self.type_nv == 'remboursement_avance':
            self.write({'approval_state': 'av_regul'})
        if self.type_nv == 'remboursement_no_avance':
            self.write({'approval_state': 'treso'})

    # Assistante ⇒ soumission pour validation : Si Remboursement > Avance
    def action_assistante_senior_manager(self):
        self.is_remboursement_greater = False
        self.write({'approval_state': 'submit'})

    @api.depends("remboursement")
    @api.onchange("remboursement")
    def _get_diff_remboursement(self):

        for rec in self:
            if rec.remboursement:
                if rec.remboursement > rec.total_amount:
                    rec.is_remboursement_greater = True
                if rec.remboursement < rec.total_amount:
                    rec.is_remboursement_greater = False
                rec.diff_remboursement = rec.total_amount - rec.remboursement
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
        for rec in self:
            if not rec.attachment_ids:
                raise ValidationError(_("Veuillez joindre une pièce justificatif !"))

    def action_sheet_move_create(self):
        self._check_info_remboursement()
        self._check_can_create_move()
        self._do_create_moves()

    def _create_piece(self, diff, move_type, journal_id, account_id, name):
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
        print(data)
        #raise ValidationError(_("remb = Avance : Clôture "))
        move = self.env['account.move'].sudo().create(data)
        move.action_post()
        return move

    def _do_create_moves(self):
        self = self.with_context(clean_context(self.env.context))  # remove default_*
        diff_remboursement = self.total_amount - self.remboursement
        #raise ValidationError(_("remb = Avance : Clôture "))
        skip_context = {
            'skip_invoice_sync': True,
            'skip_invoice_line_sync': True,
            'skip_account_move_synchronization': True,
            'check_move_validity': False,
        }
        own_account_sheets = self.filtered(lambda sheet: sheet.payment_mode == 'own_account')
        company_account_sheets = self - own_account_sheets
        if diff_remboursement == 0:
            moves = self.env['account.move'].create([sheet._prepare_bills_vals() for sheet in own_account_sheets])
            payments = self.env['account.payment'].with_context(**skip_context).create([
                expense._prepare_payments_vals() for expense in company_account_sheets.expense_line_ids
            ])
            moves |= payments.move_id
            moves.action_post()
            self.activity_update()
            return moves
        if self.remboursement < self.total_amount:
            #raise ValidationError(_("remb = Avance : Clôture "))
            moves = self.env['account.move'].create([sheet._prepare_bills_vals() for sheet in own_account_sheets])
            payments = self.env['account.payment'].with_context(**skip_context).create([
                expense._prepare_payments_vals() for expense in company_account_sheets.expense_line_ids
            ])
            moves |= payments.move_id
            moves.action_post()

            # Création de la pièce du trop perçu
            expense_name = self.name.split('\n')[0][:64]
            name = f'Trop perçu {self.employee_id.name}: {expense_name}'
            diff = self.total_amount - self.remboursement
            self._create_piece(diff, 'out_invoice', self.company_id.journal_id.id, self.company_id.account_id.id, name)

            self.activity_update()
            return moves
        if self.remboursement > self.total_amount:
            #raise ValidationError(_("remb = Avance : Clôture "))
            moves = self.env['account.move'].create([sheet._prepare_bills_vals() for sheet in own_account_sheets])
            payments = self.env['account.payment'].with_context(**skip_context).create([
                expense._prepare_payments_vals() for expense in company_account_sheets.expense_line_ids
            ])
            moves |= payments.move_id
            moves.action_post()

            # Création de la pièce du moins perçu
            expense_name = self.name.split('\n')[0][:64]
            name = f'Moins perçu {self.employee_id.name}: {expense_name}'
            diff = self.remboursement - self.total_amount
            self._create_piece(diff, 'in_invoice', self.company_id.journal_id2.id, self.company_id.account_id2.id, name)

            self.activity_update()
            return moves

    def action_open_account_moves2(self):
        self.ensure_one()
        if self.payment_mode == 'own_account':
            res_model = 'account.move'
            record_ids = self.account_move_ids2
        else:
            res_model = 'account.payment'
            record_ids = self.account_move_ids2.mapped('payment_id')

        action = {'type': 'ir.actions.act_window', 'res_model': res_model}
        if len(self.account_move_ids) == 1:
            action.update({
                'name': record_ids.name,
                'view_mode': 'form',
                'res_id': record_ids.id,
                'views': [(False, 'form')],
            })
        else:
            action.update({
                'name': _("Journal entries"),
                'view_mode': 'list',
                'domain': [('id', 'in', record_ids.ids)],
                'views': [(False, 'list'), (False, 'form')],
            })
        return action

    @api.depends('account_move_ids2')
    def _compute_nb_account_move2(self):
        for sheet in self:
            sheet.nb_account_move2 = len(sheet.account_move_ids2)
