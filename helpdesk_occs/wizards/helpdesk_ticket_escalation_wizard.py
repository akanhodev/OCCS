from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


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
    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket')

    @api.model
    def default_get(self, fields):
        res = super(HelpdeskTicketEscalationWizard, self).default_get(fields)
        ticket_id = self.env['helpdesk.ticket'].browse(self.env.context.get('active_id'))
        print(ticket_id.domaine_id.name)
        team_id = self.env['helpdesk.team'].search([('domaine_id', '=', ticket_id.domaine_id.id)], limit=1)
        res.update({
            'ticket_id': ticket_id.id,
            'team_id': team_id.id,
        })
        return res

    def action_escalate(self):
        self.ensure_one()

        ticket = self.env['helpdesk.ticket'].browse(self.env.context.get('active_id'))
        current_team_id = ticket.team_id
        if current_team_id.domaine_id.id == self.team_id.domaine_id.id and self.type == 'escalade':
            raise ValidationError(_("Vous ne pouvez pas Escalader un ticket à une même équipe !"))
        if ticket:
            #ticket._send_assigned_team_email(self.team_id)
            ticket.write({'team_id': self.team_id.id, 'reason_escalade': self.reason, 'type_operation': self.type})
            ticket.action_escalate_ticket()

            return {'type': 'ir.actions.act_window_close'}
