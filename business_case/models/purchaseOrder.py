# -*- coding:utf-8 -*-


from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError
import logging
_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def convert_to_devise(self, amount, devise_from, device_to):
        for rec in self:
            amount_convert = amount
            if devise_from != device_to:
                amount_convert = rec.currency_id.with_context(date=rec.create_date).compute(amount,
                                                                                            rec.company_id.currency_id)
            return amount_convert

    def _compute_amount_currency(self):
        for order in self:
            amount_untaxed_currency = amount_tax_currency = amount_total_currency = 0
            if order.company_id.currency_id:
                amount_untaxed_currency = order.currency_id._convert(
                    order.amount_untaxed,
                    order.company_id.currency_id,
                    order.company_id,
                    order.date_order or fields.Date.today()
                )
                amount_tax_currency = order.currency_id._convert(
                    order.amount_tax,
                    order.company_id.currency_id,
                    order.company_id,
                    order.date_order or fields.Date.today()
                )
                amount_total_currency = order.currency_id._convert(
                    order.amount_total,
                    order.company_id.currency_id,
                    order.company_id,
                    order.date_order or fields.Date.today()
                )
            order.amount_untaxed_currency = amount_untaxed_currency
            order.amount_tax_currency = amount_tax_currency
            order.amount_total_currency = amount_total_currency

    type_business = fields.Selection([('interne', 'Interne'), ('externe', "Lié à un projet")], 'Type de facture',
                                    default='externe')
    dossier_id = fields.Many2one('business.case', "Dossier", required=False)
    amount_untaxed_currency = fields.Float(string='Montant HT en dévise', store=False, readonly=False,
                                           compute='_compute_amount_currency')
    amount_tax_currency = fields.Float(string='Taxes en dévise', store=False, readonly=True,
                                       compute='_compute_amount_currency')
    amount_total_currency = fields.Float(string='Montant total en dévise', store=False, readonly=True,
                                         compute='_compute_amount_currency')

    @api.onchange('project_id')
    def _onchange_project_id(self):
        if self.project_id and self.project_id.business_case_id:
            self.type_business = 'externe'
            self.dossier_id = self.project_id.business_case_id
            self.domaine_id = self.project_id.domaine_id

    def generate_business_case_purchase(self):
        for order in self:
            if order.type_business == 'externe':
                business_case_id = self.env['business.case'].search([('id', '=', order.dossier_id.id)])
                if business_case_id:
                    business_case_id.write({
                        'out_ids': [(6, 0, order.ids)]
                    })
                    IrAttachment = self.env['ir.attachment']
                    attachments = IrAttachment.sudo().search([('res_model', '=', self._name), ('res_id', '=', order.id)])
                    if attachments:
                        for attachment in attachments:
                            IrAttachment.sudo().create({
                                'name': attachment.name,
                                'type': attachment.type,
                                'datas': attachment.datas,
                                'res_model': business_case_id._name,
                                'res_id': business_case_id.id,
                                'mimetype': attachment.mimetype,
                                'description': attachment.description,
                            })


# sector_activity_id = fields.Many2one('res.partner.sector_activity', 'Sectuer d\'activité',
    #                                      related='partner_id.sector_activity_id', store=True)


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    used_into_dc = fields.Boolean("Est pris en compte dans le total DC", default=True)