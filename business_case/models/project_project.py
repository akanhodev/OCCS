from odoo import fields, models, api
import logging
_logger = logging.getLogger(__name__)


class Projectproject(models.Model):
    _inherit = 'project.project'

    business_case_id = fields.Many2one("business.case", string="Business Case", ondelete="set null")

    @api.model_create_multi
    def create(self, vals_list):
        projects = super().create(vals_list)
        for project in projects:
            values = {
                'project_id': project.id,
                'partner_id': project.partner_id.id,
                'project_name': project.name,
                'project_ref': project.reference,
                'date': fields.Datetime.now(),
                'date_end_project': project.date,
                'date_start_project': project.date_start if project.date_start else fields.Datetime.now(),
                'date_creation': project.create_date if project.create_date else fields.Datetime.now(),
                'user_id': project.saler_user_id.id,
                'in_ids': project.opportunity_id.order_ids.filtered_domain(self.env['crm.lead']._get_lead_sale_order_domain()),
            }
            business_case = self.env['business.case'].create(values)
            if business_case:
                project.business_case_id = business_case
                (project.opportunity_id.order_ids.filtered_domain(self.env['crm.lead']._get_lead_sale_order_domain()).write({
                    'dossier_id': business_case.id,
                }))
                IrAttachment = self.env['ir.attachment']
                attachments = IrAttachment.sudo().search([('res_model', '=', self._name), ('res_id', '=', project.id)])
                if attachments:
                    for attachment in attachments:
                        new_attachment = IrAttachment.sudo().create({
                            'name': attachment.name,
                            'type': attachment.type,
                            'datas': attachment.datas,
                            'res_model': business_case._name,
                            'res_id': business_case.id,
                            'mimetype': attachment.mimetype,
                            'description': attachment.description,
                        })
        return projects

    def genrate_business_case(self):
        for project in self:
            if project.partner_id:
                orders = project.opportunity_id.order_ids.filtered_domain(
                    self.env['crm.lead']._get_lead_sale_order_domain())
                das = self.env['purchase.requisition'].search([('project_id', '=', project.id)])
                business_case = self.env['business.case'].search([('project_id', '=', project.id)])
                if not business_case:
                    data = project.reference
                    values = {
                        'name':data[:4] + 'DOC' + data[9:],
                        'project_id': project.id,
                        'partner_id': project.partner_id.id,
                        'project_name': project.name,
                        'project_ref': project.reference,
                        'date': fields.Datetime.now(),
                        'date_end_project': project.date,
                        'date_start_project': project.date_start if project.date_start else fields.Datetime.now(),
                        'date_creation': project.create_date if project.create_date else fields.Datetime.now(),
                        'user_id': project.saler_user_id.id,
                        'in_ids': orders.ids if orders else False,
                    }
                    business_case = self.env['business.case'].create(values)
                    if business_case:
                        project.business_case_id = business_case
                if orders:
                    orders.write({'dossier_id': business_case.id})
                invoices = orders.invoice_ids
                if invoices:
                    _logger.info(invoices)
                    invoices.write({
                        'dossier_id': business_case.id,
                        'type_business': 'externe',
                    })
                if das:
                    das.write({
                        'dossier_id': business_case.id,
                        'type_business': 'externe',
                    })
                    if das.purchase_ids:
                        das.purchase_ids.write({
                            'dossier_id': business_case.id,
                            'type_business': 'externe',
                        })
                        invoices = das.purchase_ids.invoice_ids
                        if invoices:
                            invoices.write({
                                'dossier_id': business_case.id,
                                'type_business': 'externe',
                            })
                IrAttachment = self.env['ir.attachment']
                attachments = IrAttachment.sudo().search([('res_model', '=', self._name), ('res_id', '=', project.id)])
                if attachments:
                    for attachment in attachments:
                        IrAttachment.sudo().create({
                            'name': attachment.name,
                            'type': attachment.type,
                            'datas': attachment.datas,
                            'res_model': business_case._name,
                            'res_id': business_case.id,
                            'mimetype': attachment.mimetype,
                            'description': attachment.description,
                        })
            else:
                _logger.warning(project.name)

