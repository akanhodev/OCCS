# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty

class ResCompany(models.Model):
    _inherit = 'res.company'

    account_id = fields.Many2one("account.account", "Compte trop perçu")
    account_id2 = fields.Many2one("account.account", "Compte moins perçu")
    journal_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Journal trop perçu")
    journal_id2 = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Journal moins perçu")