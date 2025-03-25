from odoo import fields, models, api


class HelpdeskTicketEscalation(models.Model):
    _name = 'helpdesk.ticket.escalation'
    _description = 'Historique des escalades'
    _order = 'create_date desc'

    ticket_id = fields.Many2one(
        'helpdesk.ticket',
        string='Ticket',
        required=True,
        ondelete='cascade',
    )

    from_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe source',
        required=True,
    )

    to_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe cible',
        required=True,
    )

    reason = fields.Text(
        string='Raison de l\'escalade',
        required=True,
    )

    user_id = fields.Many2one(
        'res.users',
        string='Escaladé par',
        default=lambda self: self.env.user,
        required=True,
    )

    create_date = fields.Datetime(
        string='Date d\'escalade',
        readonly=True,
    )
