from odoo import fields, models, api


class HelpdeskTicketEscalationWizard(models.TransientModel):
    _name = 'helpdesk.ticket.escalation.wizard'
    _description = 'Assistant d\'escalade de ticket'

    new_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe cible',
        required=True,
    )

    old_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe cible',
        required=True,
    )

    def action_reaffect(self):
        self.ensure_one()

        ticket = self.env['helpdesk.ticket'].browse(self.env.context.get('active_id'))
        if ticket:
            ticket.write({'team_id': self.team_id.id, 'reason_escalade': "Réaffectation du ticket"})
            ticket.action_escalate_ticket()

            return {'type': 'ir.actions.act_window_close'}
