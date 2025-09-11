#-*- coding:utf-8 -*-



from odoo import api, fields, models
from odoo.osv import expression
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)


class CRMStage(models.Model):
    _inherit = "crm.stage"

    stage_requirement_ids = fields.One2many("crm.stage.requirement", "stage_id", "Les prerequis", required=False)
    next_stage_id = fields.Many2one("crm.stage", "Etape suivante", required=False)


class CRMStageRequirement(models.Model):
    _name = "crm.stage.requirement"
    _description = "Requirement for CRM Satge"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    is_required = fields.Boolean("Est obligatoire", default=False)
    stage_id = fields.Many2one("crm.stage", "Etape", required=False)
#
#
# class CRMStageFieldRequirement(models.Model):
#     _name = "crm.stage.field_requirement"
#     _description = "Field Requirement for CRM Satge"
#
#     model_id = fields.Many2one("ir.model", "Modèle", required=False)
#     field_check = fields.Many2one("ir.model.fields", "Champ", required=True)
#     description = fields.Text("Description")
#     is_required = fields.Boolean("Est obligatoire", default=False)
#     stage_id = fields.Many2one("crm.stage", "Etape", required=False)


class CRMLeadRequirement(models.Model):
    _name = "crm.lead.requirement"
    _inherit = "crm.stage.requirement"
    _description = "Requirement for CRM Satge"

    is_completed = fields.Boolean("Est rempli?", default=False)
    lead_id = fields.Many2one("crm.lead", "Opportunite", required=False)


class CRMLead(models.Model):
    _inherit = "crm.lead"

    requirement_ids = fields.One2many("crm.lead.requirement", "lead_id", "les Prerequis")
    technical_offer = fields.Binary("Dossier technique")
    technical_offer_new = fields.Many2one("ir.attachment", "Dossier technique")
    ebitda_file = fields.Binary("EBITDA")
    ca_reel = fields.Float("CA REEL", required=True, compute="_compute_all_residuel_amount")
    total_other_expenses = fields.Float("Total autres dépenses", required=True, compute="_compute_all_residuel_amount")
    total_expense_indirect = fields.Float("Total dépenses indirectes", required=True, compute="_compute_all_residuel_amount")
    total_margin = fields.Float("Marge totale", required=True, compute="_compute_all_residuel_amount")
    deposit_required = fields.Boolean("Acompte obligatoire", default=True)
    project_conditon_generate = fields.Boolean("Verification des conditions de generation de projet", compute="_check_project_generation")
    invoice_checking = fields.Boolean("Facturation OK", default=False)
    sale_bc_chacking = fields.Boolean("BC client OK", default=False)
    sale_line_ids = fields.One2many("crm.lead.sale_line", "lead_id", "Lines a facturer")
    invoice_count = fields.Integer(string="Invoice Count", compute='_get_invoiced')
    invoice_ids = fields.Many2many(comodel_name='account.move', string="Invoices", compute='_get_invoiced',
        copy=False)
    invoice_amount_total = fields.Float(
        string="Montant facturé",
        store=False,  # mets True si tu veux stocker, ajoute alors depends et recompute
        #currency_field='company_currency_id',
        help="Total des montants facturés liés à cette opportunité."
    )

    company_currency_id = fields.Many2one(
        related='company_id.currency_id',
        string="Devise société",
        readonly=True
    )

    @api.model # ajuste les depends si store=True
    def _compute_invoice_amount_total(self):
        # Exemple: somme des factures client associées via le champ 'invoice_origin' ou un lien custom
        AccountMove = self.env['account.move']
        for lead in self:
            # À adapter selon ton lien (ex: lead_id sur account.move, ou via sale.order)
            moves = AccountMove.search([
                ('move_type', 'in', ['out_invoice', 'out_refund']),
                ('state', '=', 'posted'),
                ('invoice_origin', 'ilike', lead.name),  # EXEMPLE simple
            ], limit=0)
            total = sum(m.amount_total_signed for m in moves)
            lead.invoice_amount_total = total

    def converted_amount(self, amount, from_currency, to_currency, company, date):
        amount = from_currency._convert(
                amount,
                to_currency,
                company,
                date
            )
        return amount

    def _compute_all_residuel_amount(self):
        for lead in self:
            ca_reel = total_other_expenses = total_expense_indirect = total_margin = 0
            if lead.order_ids:
                for order in lead.order_ids.filtered(lambda o: o.state == 'sale'):
                    ca_reel += self.converted_amount(order.amount_untaxed, order.currency_id, order.company_id.currency_id,
                                                          order.company_id, order.date_order)
                    total_other_expenses += self.converted_amount(order.other_expenses, order.currency_id, order.company_id.currency_id,
                                                          order.company_id, order.date_order)
                    total_expense_indirect += self.converted_amount(order.expense_indirect, order.currency_id, order.company_id.currency_id,
                                                order.company_id, order.date_order)
                    total_margin += self.converted_amount(order.margin, order.currency_id, order.company_id.currency_id,
                                                order.company_id, order.date_order)
            lead.ca_reel = ca_reel
            lead.total_other_expenses = total_other_expenses
            lead.total_expense_indirect = total_expense_indirect
            lead.total_margin = total_margin

    @api.model
    @api.depends('order_ids')
    def _get_invoiced(self):
        # The invoice_ids are obtained thanks to the invoice lines of the SO
        # lines, and we also search for possible refunds created directly from
        # existing invoices. This is necessary since such a refund is not
        # directly linked to the SO.
        for lead in self:
            company_currency = lead.company_currency or self.env.company.currency_id
            orders = lead.order_ids.filtered_domain(self._get_lead_sale_order_domain())
            invoices = orders.order_line.invoice_lines.move_id.filtered(
                lambda r: r.move_type in ('out_invoice', 'out_refund'))
            invoice_amount_total = sum(inv.currency_id._convert( inv.amount_untaxed, company_currency,
                             inv.company_id, fields.Date.today()) for inv in invoices) if invoices else 0.0
            lead.invoice_amount_total = invoice_amount_total
            lead.invoice_ids = invoices
            lead.invoice_count = len(invoices)

    def action_view_invoice(self):
        self.ensure_one()
        # action = self.env["ir.actions.actions"]._for_xml_id("sale.action_orders")
        # action['context'] = {
        #     'search_default_partner_id': self.partner_id.id,
        #     'default_partner_id': self.partner_id.id,
        #     'default_opportunity_id': self.id,
        # }
        # action['domain'] = expression.AND([[('opportunity_id', '=', self.id)], self._get_lead_sale_order_domain()])
        # orders = self.order_ids.filtered_domain(self._get_lead_sale_order_domain())
        # if len(orders) == 1:
        #     action['views'] = [(self.env.ref('sale.view_order_form').id, 'form')]
        #     action['res_id'] = orders.id
        return True

    def _search_invoice_ids(self, operator, value):
        if operator == 'in' and value:
            self.env.cr.execute("""
                    SELECT array_agg(so.id)
                        FROM sale_order so
                        JOIN sale_order_line sol ON sol.order_id = so.id
                        JOIN sale_order_line_invoice_rel soli_rel ON soli_rel.order_line_id = sol.id
                        JOIN account_move_line aml ON aml.id = soli_rel.invoice_line_id
                        JOIN account_move am ON am.id = aml.move_id
                    WHERE
                        am.move_type in ('out_invoice', 'out_refund') AND
                        am.id = ANY(%s)
                """, (list(value),))
            so_ids = self.env.cr.fetchone()[0] or []
            return [('id', 'in', so_ids)]
        elif operator == '=' and not value:
            # special case for [('invoice_ids', '=', False)], i.e. "Invoices is not set"
            #
            # We cannot just search [('order_line.invoice_lines', '=', False)]
            # because it returns orders with uninvoiced lines, which is not
            # same "Invoices is not set" (some lines may have invoices and some
            # doesn't)
            #
            # A solution is making inverted search first ("orders with invoiced
            # lines") and then invert results ("get all other orders")
            #
            # Domain below returns subset of ('order_line.invoice_lines', '!=', False)
            order_ids = self._search([
                ('order_line.invoice_lines.move_id.move_type', 'in', ('out_invoice', 'out_refund'))
            ])
            return [('id', 'not in', order_ids)]
        return [
            ('order_line.invoice_lines.move_id.move_type', 'in', ('out_invoice', 'out_refund')),
            ('order_line.invoice_lines.move_id', operator, value),
        ]

    def _check_project_generation(self):
        for lead in self:
            sale_orders = lead.order_ids.filtered_domain(self._get_lead_sale_order_domain())
            lead.invoice_checking = False
            lead.sale_bc_chacking = False
            if sale_orders:
                if len(sale_orders) >= 1:
                    lead.sale_bc_chacking = True
            if lead.deposit_required:
                amount_invoices = sum(x.amount_residual for x in lead.invoice_ids)
                if amount_invoices == 0:
                    lead.invoice_checking = True
            else:
                lead.invoice_checking = True

    def action_generate_call_of_tender(self):
        for res in self:
            return True

    def _check_project_generation(self):
        for rec in self:
            project_ok = True
            if not rec.technical_offer:
                project_ok = False
            if not rec.ebitda_file:
                project_ok = False

    @api.model
    def default_get(self, fields):
        rec = super(CRMLead, self).default_get(fields)
        stages = self.env['crm.stage'].search([])
        requits = []
        for stage in stages:
            for el in stage.stage_requirement_ids:
                requit = {
                    'name': el.name,
                    'description': el.description,
                    'is_required': el.is_required,
                    'stage_id': el.stage_id.id,
                }
                requits.append(requit)
        rec.update({
            'requirement_ids': requits
        })
        return rec

    def _prepare_opportunity_new_quotation_context(self):
        """ Prepares the context for a new quotation (sale.order) by sharing the values of common fields """
        self.ensure_one()
        order_line = []
        for record in self.sale_line_ids:
            order_line.append((0, 0,{
                'product_id': record.product_id.id,
                'name': record.name,
                'product_uom_qty': record.product_uom_quantity,
                'price_unit': record.price_unit,
                'tax_id': [(6, 0, record.tax_id.ids)],
            }))
        quotation_context = {
            'opportunity_id': self.id,
            'partner_id': self.partner_id.id,
            'campaign_id': self.campaign_id.id,
            'medium_id': self.medium_id.id,
            'origin': self.name,
            'source_id': self.source_id.id,
            'company_id': self.company_id.id or self.env.company.id,
            'tag_ids': [(6, 0, self.tag_ids.ids)],
            'order_line': order_line,
        }
        if self.team_id:
            quotation_context['team_id'] = self.team_id.id
        if self.user_id:
            quotation_context['user_id'] = self.user_id.id
        return quotation_context

    def action_generate_new_quotation(self):
        sale_obj = self.env['sale.order']
        data = self._prepare_opportunity_new_quotation_context()
        if data:
            sale = sale_obj.create(data)
            if sale:
                return {
                    'name': "Sale Order",
                    'type': 'ir.actions.act_window',
                    'view_type': 'form',
                    'view_mode': 'form',
                    'res_model': 'sale.order',
                    'view_id': self.env.ref('sale.view_order_form').id,
                    'target': "new",
                    'res_id': sale.id
                }

    def action_generate_sale_quotations_new(self):
        if not self.partner_id:
            return self.env["ir.actions.actions"]._for_xml_id("sale_crm.crm_quotation_partner_action")
        else:
            return self.action_generate_new_quotation()

    def _generate_project(self):
        pject_obj = self.env["project.project"]

    @api.onchange("checklist_progress")
    def check_progess_checklist(self):
        for res in self:
            if res.stage_id.next_stage_id:
                if res.checklist_progress == 100:
                    res.stage_id = res.stage_id.next_stage_id


class lead_line(models.Model):
    _name = 'crm.lead.sale_line'
    _description = "Lead  Sale Line"

    lead_id = fields.Many2one('crm.lead',string ="crm")
    product_id = fields.Many2one('product.product', string='Produit',required = True)
    name = fields.Text(string='Description', required = True)
    product_uom_quantity = fields.Float(string='Quantite', digits='Product Unit of Measure', required=True, default=1.0)
    product_uom = fields.Many2one('uom.uom', string='UdM',domain="[('category_id', '=', product_uom_category_id)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id')
    price_unit = fields.Float('Prix unitaire', default=0.0)
    tax_id = fields.Many2many('account.tax', string='Taxes')

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.write({
                        'name'                      : self.product_id.name,
                        'price_unit'                : self.product_id.lst_price,
                        'product_uom'               : self.product_id.uom_id.id
                      })







