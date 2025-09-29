from odoo import models, fields, api


class ResPartnerRejectionWizard(models.TransientModel):
    _name = 'res.partner.rejection.wizard'
    _description = 'Assistant de rejet des clients'

    rejection_reason = fields.Text('Motif du rejet', required=False)

    def action_reject(self):
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')
        object = self.env[active_model].browse(active_id)
        if object:
            object.write({
                'state': 'rejected',
                'rejection_reason': self.rejection_reason,
                'date_reject': fields.Datetime.now(),
                'rejected_by': self.env.user.id
            })
        return {'type': 'ir.actions.act_window_close'}

