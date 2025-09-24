from odoo import models, fields, api


class SaleOrderRejectionWizard(models.TransientModel):
    _name = 'sale.order.rejection.wizard'
    _description = 'Assistant de rejet de commande'

    rejection_reason = fields.Text('Motif du rejet', required=False)

    def action_reject(self):
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')
        order = self.env[active_model].browse(active_id)
        if order:
            order.write({
                'state': 'rejected',
                'rejection_reason': self.rejection_reason,
                'date_reject': fields.Datetime.now(),
                'rejected_by': self.env.user.id
            })
        return {'type': 'ir.actions.act_window_close'}