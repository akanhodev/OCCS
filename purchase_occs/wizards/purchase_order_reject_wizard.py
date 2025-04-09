from odoo import models, fields, api


class PurchaseOrderRejectionWizard(models.TransientModel):
    _name = 'purchase.order.rejection.wizard'
    _description = 'Assistant de rejet de commande'

    order_id = fields.Many2one('purchase.order', string='Commande', required=True)
    rejection_reason = fields.Text('Motif du rejet', required=True)

    def action_reject(self):
        self.ensure_one()
        self.order_id.write({
            'validation_state': 'rejected',
            'rejection_reason': self.rejection_reason,
        })
        return {'type': 'ir.actions.act_window_close'}