# -*- coding: utf-8 -*-
from datetime import timedelta, time

from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty
import logging

_logger = logging.getLogger(__name__)


class HrContractCategory(models.Model):
    _name = 'hr.contract.category'
    _description = "Gestion des cetegories d'employee"
    _order = 'sequence'

    name = fields.Char('Désignation')
    code = fields.Char('Code')
    sequence = fields.Integer('Séquence')
    description = fields.Text('Description')


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    emploi_category_id = fields.Many2one("hr.contract.category", "Emploi/Catégorie")
    direction_id = fields.Many2one('hr.department', 'Direction', domain="[('type', '=', 'direction')]")
    department_id = fields.Many2one('hr.department', 'Département', domain="[('type', '=', 'department')]")
    service_id = fields.Many2one('hr.department', 'Service', domain="[('type', '=', 'service')]")


class HrDepartemet(models.Model):
    _inherit = "hr.department"
    _rec_name = 'name'

    type = fields.Selection([
        ('direction', 'Direction'),
        ('department', 'Departement'),
        ('service', 'Service'),
    ], "Type")
    company_id = fields.Many2one('res.company', string='Company', index=True)
    parent_id = fields.Many2one('hr.department', string='Parent Department', index=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', tracking=True, domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]")