# models/helpdesk_service.py

from odoo import models, fields, api, _


class HelpdeskTicketEscalationHistory(models.Model):
    _name = 'helpdesk.ticket.action.done_history'
    _description = 'Historique des actions menée'
    _order = 'date desc'

    date = fields.Datetime(string='Date début', required=True, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Agent', default=lambda self: self.env.user.id)
    action_done = fields.Text(string='Action')
    result = fields.Text(string='Résultat')
    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket', required=True, ondelete='cascade')
