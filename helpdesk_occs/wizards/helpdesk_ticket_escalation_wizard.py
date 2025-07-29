from odoo import fields, models, api


class HelpdeskTicketEscalationWizard(models.TransientModel):
    _name = 'helpdesk.ticket.escalation.wizard'
    _description = 'Assistant d\'escalade de ticket'

    ticket_id = fields.Many2one(
        'helpdesk.ticket',
        string='Ticket',
        required=True,
    )

    team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe cible',
        required=True,
    )

    reason = fields.Text(
        string='Raison de l\'escalade',
        required=True,
    )

    def action_escalate(self):
        self.ensure_one()

        # Créer l'historique d'escalade
        self.env['helpdesk.ticket.escalation'].create({
            'ticket_id': self.ticket_id.id,
            'from_team_id': self.ticket_id.team_id.id,
            'to_team_id': self.team_id.id,
            'reason': self.reason,
        })

        # Mettre à jour le ticket
        self.ticket_id.write({
            'team_id': self.team_id.id,
            'escalation_team_id': self.team_id.id,
        })

        return {'type': 'ir.actions.act_window_close'}
