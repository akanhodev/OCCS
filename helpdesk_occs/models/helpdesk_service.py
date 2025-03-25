# models/helpdesk_service.py

from odoo import models, fields, api, _


class HelpdeskService(models.Model):
    _name = 'helpdesk.service'
    _description = 'Services SAV'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, name'

    name = fields.Char(string='Nom du service', required=True, tracking=True)
    sequence = fields.Integer(default=10)
    code = fields.Char(string='Code', tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    team_ids = fields.Many2many('helpdesk.team', string='Équipes en charge', tracking=True)
    sla_ids = fields.Many2many('helpdesk.sla', string='SLAs applicables')