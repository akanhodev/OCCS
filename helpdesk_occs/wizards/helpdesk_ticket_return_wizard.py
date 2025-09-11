from odoo import models, fields, api
from odoo.exceptions import UserError


class HelpdeskTicketReturndWizard(models.TransientModel):
    _name = 'helpdesk.ticket.return.wizard'
    _description = 'Retour de ticket'

    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket')
    observation = fields.Text('Raison')

    @api.model
    def default_get(self, fields):
        res = super(HelpdeskTicketReturndWizard, self).default_get(fields)
        active_ids = self.env.context.get('active_ids', [])
        res.update({
            'ticket_id': active_ids[0] if active_ids else False,
        })
        return res

    def action_return_ticket(self):
        self.ensure_one()
        if self.ticket_id:
            self.env['helpdesk.return.reason'].create({
                'date': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'observation': self.observation,
                'ticket_id': self.ticket_id.id,
            })
            self.ticket_id.action_return_ticket()
        return {'type': 'ir.actions.act_window_close'}