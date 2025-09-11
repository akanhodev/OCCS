# -*- coding:utf-8 -*-
from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError


class SaleOrderSource(models.Model):
    _name = "sale.order.source"
    _description = "Source de provenance"

    name = fields.Char("Libellé", required=True)
    description = fields.Text("Description")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def convert_to_devise(self):
        for order in self:
            amount = 0
            if order.pricelist_id.currency_id:
                amount = order.pricelist_id.currency_id._convert(
                    order.amount_untaxed,
                    order.company_id.currency_id,
                    order.company_id,
                    order.date_order or fields.Date.today()
                )
            order.amount_untaxed_currency = amount
            order.amount_tax_currency = order.amount_tax and order.pricelist_id.currency_id._convert(
                order.amount_tax,
                order.company_id.currency_id,
                order.company_id,
                order.date_order or fields.Date.today()
            )
            order.amount_total_currency = order.amount_total and order.pricelist_id.currency_id._convert(
                order.amount_total,
                order.company_id.currency_id,
                order.company_id,
                order.date_order or fields.Date.today()
            )

    amount_untaxed_currency = fields.Monetary(string='Montant HT en dévise', store=True, readonly=True,
                                        track_visibility='always', compute='convert_to_devise')
    amount_tax_currency = fields.Monetary(string='Taxes en dévise', store=True, readonly=True,
                                       compute='convert_to_devise')
    amount_total_currency = fields.Monetary(string='Montant total en dévise', store=True, readonly=True,
                                         compute='convert_to_devise')
    dossier_id = fields.Many2one('business.case', "Dossier", required=False)
    sector_activity_id = fields.Many2one('res.partner.industry', 'Sectuer d\'activité',
                                        related='partner_id.industry_id', store=True)
    source_id = fields.Many2one('sale.order.source', 'Provenance', required=False)
