from odoo import fields, models, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        for order in self:
            project = self.env['project.project'].create({
                'name': f"Project {order.name}",
                'sale_order_id': order.id,
                'segmentation_id': order.partner_id.segmentation_id.id,
                'partner_id': order.partner_id.id,
            })
            order.project_id = project.id
        return res
