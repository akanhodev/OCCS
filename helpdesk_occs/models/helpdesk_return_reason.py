# models/helpdesk_service.py

from odoo import models, fields, api, _


class HelpdeskTicketReturnReason(models.Model):
    _name = 'helpdesk.return.reason'
    _description = 'Historique des retours de ticket'
    _order = 'date desc'

    date = fields.Datetime(string='Date début', required=True, default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Agent', default=lambda self: self.env.user.id)
    observation = fields.Text(string='Raison', help="Raison du retour du ticket")
    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket', required=True, ondelete='cascade')
