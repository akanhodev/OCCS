from odoo import fields, models, api


class HelpdeskTicketEscalationWizard(models.TransientModel):
    _name = 'helpdesk.ticket.escalation.wizard'
    _description = 'Assistant d\'escalade de ticket'

    team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe cible',
        required=True,
    )
    type = fields.Selection([('escalade', "Escalade"), ('reassignation', "Reassignation")], default='escalade',
                            string="Type d'opération", required=True)
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)

    reason_id = fields.Many2one(
        'helpdesk.reason',
        string='Motif',
        tracking=True,
        domain="[('domaine_id', '=', domaine_id)]",
    )
    sub_reason_id = fields.Many2one(
        'helpdesk.reason',
        string='Sous-motif',
        tracking=True,
    )

    reason = fields.Text(
        string='Raison de l\'escalade',
        required=True,
    )

    def action_escalate(self):
        self.ensure_one()

        ticket = self.env['helpdesk.ticket'].browse(self.env.context.get('active_id'))
        if ticket:
            ticket.write({'team_id': self.team_id.id, 'reason_escalade': self.reason, 'type_operation': self.type})
            ticket.action_escalate_ticket()

            return {'type': 'ir.actions.act_window_close'}
