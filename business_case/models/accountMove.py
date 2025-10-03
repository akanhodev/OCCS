# -*- coding:utf-8 -*-


from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError


class AccountInvoice(models.Model):
    _inherit = "account.move"

    def convert_to_devise(self, amount, devise_from, device_to):
        amount_convert = amount
        if devise_from != device_to:
            amount_convert = amount / devise_from.rate
        return amount_convert

    # @api.depends('invoice_line_ids.price_total')
    # def _amount_all_currency(self):
    #     for inv in self:
    #         Taxes = False
    #         amount_untaxed_currency = amount_tax_currency = 0.0
    #         lines = inv.invoice_line_ids.filtered(lambda l: l.used_into_dc is True)
    #         amount_untaxed_currency = sum(line.price_subtotal for line in lines)
    #         for line in lines:
    #             currency = line.move_id and line.move_id.currency_id or None
    #             price = line.price_unit * (1 - (line.discount or 0.0) / 100.0)
    #             l_taxes = line.tax_ids.compute_all(price, currency, line.quantity, product=line.product_id,
    #                                                           partner=line.move_id.partner_id)
    #             if l_taxes:
    #                 amount_tax_currency += sum(taxe['amount'] for taxe in l_taxes['taxes'])
    #
    #         print(amount_tax_currency)
    #         amount_total_currency = amount_untaxed_currency + amount_tax_currency
    #         sign = inv.type in ['in_refund', 'out_refund'] and -1 or 1
    #         inv.amount_untaxed_currency = inv.convert_to_devise(amount_untaxed_currency * sign, inv.currency_id, inv.company_id.currency_id)
    #         inv.amount_tax_currency = inv.convert_to_devise(amount_tax_currency * sign, inv.currency_id, inv.company_id.currency_id)
    #         inv.amount_total_currency = inv.convert_to_devise(amount_total_currency * sign, inv.currency_id, inv.company_id.currency_id)

    def _compute_amount_currency(self):
        for invoice in self:
            amount_untaxed_currency = amount_tax_currency = amount_total_currency = 0
            if invoice.company_id.currency_id:
                amount_untaxed_currency = invoice.currency_id._convert(
                    invoice.amount_untaxed,
                    invoice.company_id.currency_id,
                    invoice.company_id,
                    invoice.invoice_date or fields.Date.today()
                )
                amount_tax_currency = invoice.currency_id._convert(
                    invoice.amount_tax,
                    invoice.company_id.currency_id,
                    invoice.company_id,
                    invoice.invoice_date or fields.Date.today()
                )
                amount_total_currency = invoice.currency_id._convert(
                    invoice.amount_total,
                    invoice.company_id.currency_id,
                    invoice.company_id,
                    invoice.invoice_date or fields.Date.today()
                )
            invoice.amount_untaxed_currency = amount_untaxed_currency
            invoice.amount_tax_currency = amount_tax_currency
            invoice.amount_total_currency = amount_total_currency

    amount_untaxed_currency = fields.Float(string='Montant HT en dévise', store=False, readonly=False, compute='_compute_amount_currency')
    amount_tax_currency = fields.Float(string='Taxes en dévise', store=False, readonly=True, compute='_compute_amount_currency')
    amount_total_currency = fields.Float(string='Montant total en dévise', store=False, readonly=True, compute='_compute_amount_currency')
    type_business = fields.Selection([('interne', 'Interne'), ('externe', "Lié à un projet")], 'Type de facture',
                                    default='interne')
    dossier_id = fields.Many2one('business.case', "Dossier commercial", required=False)

    @api.onchange('project_id')
    def _onchange_project_id(self):
        if self.project_id and self.project_id.business_case_id:
            self.type_business = 'externe'
            self.dossier_id = self.project_id.business_case_id
            self.domaine_id = self.project_id.domaine_id


class AccountInvoiceLine(models.Model):
    _inherit = "account.move.line"

    used_into_dc = fields.Boolean("Est pris en compte dans le total DC", default=True)
    dossier_id = fields.Many2one('business.case', "Dossier commercial", related="move_id.dossier_id", required=False)
