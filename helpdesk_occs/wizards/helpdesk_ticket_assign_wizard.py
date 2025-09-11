from odoo import models, fields, api
from odoo.exceptions import UserError


class HelpdeskTicketAssignWizard(models.TransientModel):
    _name = 'helpdesk.ticket.assign.wizard'
    _description = 'Assistant d\'assignation de ticket'

    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket', required=True)
    team_id = fields.Many2one('helpdesk.team', string='Équipe')
    user_id = fields.Many2one(
        'res.users',
        string='Assigné à',
        domain="[('id', 'in', available_user_ids)]"
    )
    available_user_ids = fields.Many2many(
        'res.users',
        compute='_compute_available_users'
    )
    note = fields.Text('Note d\'assignation')

    @api.depends('team_id')
    def _compute_available_users(self):
        for wizard in self:
            if wizard.team_id:
                wizard.available_user_ids = wizard.team_id.member_ids
            else:
                wizard.available_user_ids = self.env['res.users'].search([])

    def action_assign(self):
        self.ensure_one()
        if not self.user_id:
            raise UserError('Veuillez sélectionner un utilisateur')

        self.ticket_id.write({
            'user_id': self.user_id.id,
            'team_id': self.team_id.id,
        })

        # Créer une note dans le chatter
        if self.note:
            self.ticket_id.message_post(
                body=f"Ticket assigné à {self.user_id.name}\nNote: {self.note}",
                message_type='comment'
            )
        self.ticket_id._send_assigned_email(self.user_id)
        return {'type': 'ir.actions.act_window_close'}