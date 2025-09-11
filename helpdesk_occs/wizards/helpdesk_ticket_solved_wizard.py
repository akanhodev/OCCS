from odoo import models, fields, api
from odoo.exceptions import UserError


class HelpdeskTicketSolvedWizard(models.TransientModel):
    _name = 'helpdesk.ticket.solved.wizard'
    _description = 'Resolution de ticket'

    ticket_id = fields.Many2one('helpdesk.ticket', string='Ticket')
    rootcause_id = fields.Many2one('helpdesk.rootcause', string='Catégorie de rootcause')
    rootcause = fields.Char('Root cause')
    resolution_details = fields.Text('Détails de la résolution',
                                     help="Expliquez comment le ticket a été résolu")
    observation = fields.Text('Observation', required=False)

    @api.model
    def default_get(self, fields):
        res = super(HelpdeskTicketSolvedWizard, self).default_get(fields)
        active_ids = self.env.context.get('active_ids', [])
        res.update({
            'ticket_id': active_ids[0] if active_ids else False,
        })
        return res

    def action_solved_ticket(self):
        self.ensure_one()
        if self.ticket_id:
            self.ticket_id.write({
                'rootcause_id': self.rootcause_id.id,
                'rootcause': self.rootcause,
                'observation': self.observation,
                'resolution_details': self.resolution_details,
            })
            self.ticket_id.action_solved_ticket()
        return {'type': 'ir.actions.act_window_close'}