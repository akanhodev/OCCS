from odoo import fields, models, api

import logging
_logger = logging.getLogger(__name__)

class CRMLead(models.Model):
    _inherit = 'crm.lead'


    def write(self, vals):
        if vals.get("stage_id"):
            new_stage_id = self.env["crm.stage"].browse(vals.get("stage_id"))
            if new_stage_id.is_won:
                project = self.env["project.project"].sudo().search([('opportunity_id', '=', self.id)])
                if not project:
                    project_vals = {
                        'name': f"Project {self.name}",
                        'partner_id': self.partner_id.id,
                        'segmentation_id': self.partner_id.segmentation_id.id,
                        'saler_user_id': self.user_id.id,
                        'ca_sale': self.ca_reel,
                        'sale_margin': self.total_margin,
                        'service_charge': self.total_other_expenses + self.total_expense_indirect,
                        'technical_offer': self.technical_offer,
                        'ebitda_file': self.ebitda_file,
                        'opportunity_id': self.id,
                        'domaine_id': self.domaine_id.id,
                        'sale_order_ids' : self.order_ids.ids
                    }
                    project = self.env['project.project'].sudo().create(project_vals)
                    IrAttachment = self.env['ir.attachment']

                    attachments = IrAttachment.sudo().search([('res_model', '=', 'crm.lead'), ('res_id', '=', self.id)])
                    if attachments:
                        for attachment in attachments:
                            new_attachment = IrAttachment.sudo().create({
                                'name': attachment.name,
                                'type': attachment.type,
                                'datas': attachment.datas,
                                'res_model': "project.project",
                                'res_id': project.id,
                                'mimetype': attachment.mimetype,
                                'description': attachment.description,
                            })
        return super(CRMLead, self).write(vals)

    def action_set_won(self):
        """ Won semantic: probability = 100 (active untouched) """
        result = super(CRMLead, self).action_set_won()
        return result

    def action_set_won_rainbowman(self):
        result = super(CRMLead, self).action_set_won_rainbowman()
        return result
