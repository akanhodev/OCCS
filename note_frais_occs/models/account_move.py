# -*- coding: utf-8 -*-
from datetime import timedelta, time

from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty
import logging

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = "account.move"

    expense_sheet_id2 = fields.Many2one(comodel_name='hr.expense.sheet', ondelete='set null', copy=False, index='btree_not_null')

class AccountBankStatementLine(models.Model):

    _inherit = 'account.bank.statement.line'

    hr_expense_sheet_id = fields.Many2one("hr.expense.sheet")
    hr_expense_sheet_id2 = fields.Many2one("hr.expense.sheet")