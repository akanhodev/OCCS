# models/helpdesk_service.py

from odoo import models, fields, api, _


class HelpdeskTicketEscalationHistory(models.Model):
    _name = 'helpdesk.ticket.escalation.history'
    _description = 'Historique des escalades de tickets'
    _order = 'date_start desc'

    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket', required=True, ondelete='cascade')
    team_id = fields.Many2one('helpdesk.team', string='Équipe', required=True)
    stage_id = fields.Many2one('helpdesk.stage', string='Étape', required=True)
    user_id = fields.Many2one('res.users', string='Assigné à')
    date_start = fields.Datetime(string='Date début', required=True, default=fields.Datetime.now)
    date_end = fields.Datetime(string='Date fin')
    duration = fields.Float(string='Durée (heures)', compute='_compute_duration', store=True)
    reason = fields.Text(
        string='Raison de l\'escalade',
        required=True,
    )
    type = fields.Selection([('escalade', "Escalade"), ('reassignation', "Reassignation")], default='escalade',
                            string="Type d'opération", required=False)

    @api.depends('date_start', 'date_end')
    def _compute_duration(self):
        for record in self:
            if record.date_start and record.date_end:
                duration = record.date_end - record.date_start
                record.duration = duration.total_seconds() / 3600
            else:
                record.duration = 0.0
