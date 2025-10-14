# -*- coding:utf-8 -*-
from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError

import logging
_logger = logging.getLogger(__name__)


class BusinessCase(models.Model):
    _name = "business.case"
    _inherit = ['portal.mixin', 'mail.thread.main.attachment', 'mail.activity.mixin', 'sequence.mixin']
    _order = 'date desc, name desc, id desc'
    #_rec_names_search = ['name', 'partner_id.name', 'project_name', 'ref']
    _rec_names_search = ['name', 'partner_id.name', 'project_name']
    _description = "Gestion des Business Case"

    def send_notification(self, email_id, context=None):
        self.ensure_one()
        template_id = self.env['ir.model.data'].get_object_reference('business_case', email_id)
        try:
            mail_templ = self.env['mail.template'].browse(template_id[1])
            result = mail_templ.send_mail(res_id=self.id, force_send=True)
            return True
        except:
            return False

    @api.model_create_multi
    def create(self, list_vals):
        for vals in list_vals:
            date1 = vals['date']
            date2 = date1.strftime('%Y-%m-%d')
            d = date2[:10]
            # sequence_date = vals['date'][:10]
            # sequence = vals['date'][:10]
            if vals.get('name', _('/')) == _('/'):
                vals['name'] = self.env['ir.sequence'].with_context(ir_sequence_date=d, ir_sequence_date_range=d).\
                                       next_by_code('business.case') or _('/')
        result = super(BusinessCase, self).create(list_vals)
        return result

    def convert_to_devise(self, amount, devise_from, device_to):
        amount_convert = amount
        if devise_from != device_to:
            amount_convert = amount/devise_from.rate
        return amount_convert

    @api.depends('in_ids')
    def _compute_all_amount(self):
        for dossier in self:
            amount_in_prov = amount_in_def = amount_out_prov = amount_out_def = amount_decaissement = 0.0
            if dossier.in_ids:
                amount_in_prov = sum([x.amount_untaxed for x in dossier.in_ids])
            #                dossier.amount_business_provisoire = 0 #amount_in_prov
            if dossier.in_invoice_ids:
                amount_in_def = sum([x.amount_untaxed for x in dossier.in_invoice_ids])
                amount_to_cash = amount_received = 0
                for x in dossier.in_invoice_ids:
                    to_pay = x.amount_residual
                    po_paid = x.amount_total - x.amount_residual
                    montant_paye = montant_a_paye = 0
                    if x.amount_tax:
                        perc = (x.amount_untaxed / x.amount_total)
                        montant_a_paye = to_pay * perc
                        montant_paye = po_paid * perc
                    amount_to_cash += self.convert_to_devise(montant_a_paye, x.currency_id, dossier.currency_id)
                    amount_received += self.convert_to_devise(montant_paye, x.currency_id, dossier.currency_id)
                    print(amount_received)
                dossier.amount_to_cash = amount_to_cash
                dossier.amount_received = amount_received
            else:
                dossier.amount_to_cash = 0
                dossier.amount_received = 0
            if dossier.out_ids:
                amount_out_prov = sum([x.amount_untaxed for x in dossier.out_ids])
            if dossier.out_invoice_ids:
                amount_out_def = sum([x.amount_untaxed for x in dossier.out_invoice_ids])
                amount_po_paid = amount_po_to_cash = 0
                for x in dossier.out_invoice_ids:
                    to_pay = x.amount_residual
                    po_paid = x.amount_total - x.amount_residual
                    montant_paye = montant_a_paye = 0
                    if x.amount_tax:
                        perc = (x.amount_untaxed / x.amount_total)
                        montant_a_paye = to_pay * perc
                        montant_paye = po_paid * perc
                    amount_po_to_cash += self.convert_to_devise(montant_a_paye, x.currency_id, dossier.currency_id)
                    amount_po_paid += self.convert_to_devise(montant_paye, x.currency_id, dossier.currency_id)
                dossier.amount_po_paid = amount_po_paid
                dossier.amount_po_to_cash = amount_po_to_cash
            else:
                dossier.amount_po_paid = 0
                dossier.amount_po_to_cash = 0
            if dossier.disbursement_ids:
                amount_decaissement = sum(
                    [x.amount for x in dossier.disbursement_ids.filtered(lambda d: d.state == 'done')])
            marge_prov = amount_in_prov - (amount_out_prov + sum([x.amount for x in dossier.disbursement_ids]))
            marge_def = amount_in_def - (amount_out_def + amount_decaissement)
            if amount_in_prov != 0:
                perc_marge_prov = (marge_prov / amount_in_prov) * 100
            else:
                perc_marge_prov = 0
            if amount_in_def != 0:
                perc_marge_def = (marge_def / amount_in_def) * 100
                dossier.amount_ca_definitive = amount_in_def
            else:
                perc_marge_def = 0
                dossier.amount_ca_definitive = 0
            dossier.amount_business_provisoire = amount_in_prov
            dossier.backlog = amount_in_prov - amount_in_def
            dossier.depense_provisoire = amount_out_prov
            dossier.depense_definitive = amount_out_def + amount_decaissement
            dossier.marge_provisoire = marge_prov
            dossier.perc_marge_provisoire = perc_marge_prov
            dossier.marge_definitive = marge_def
            dossier.perc_marge_definitive = perc_marge_def
            dossier.other_depense = amount_decaissement

    @api.model
    def _get_default_team(self):
        return self.env['crm.team']._get_default_team_id()

    def _get_all_count(self):
        for dossier in self:
            dossier.update({
                'sale_count': len(dossier.in_ids),
                'invoice_count': len(dossier.in_invoice_ids),
                'purchase_count': len(dossier.out_ids),
                'pinvoice_count': len(dossier.out_invoice_ids),
                'disbursement_count': len(dossier.disbursement_ids),
                'da_count': len(dossier.da_ids)
            })

    def _compute_stock_depense(self):
        for dc in self:
            amount = 0
            m_lines = self.env['account.move.line'].search([('dossier_id', '=', dc.id)])
            print(m_lines)
            if m_lines:
                for line in m_lines:
                    l_balance = line.debit - line.credit
                    amount += l_balance
            print(amount)
            dc.depense_stock = amount

    name = fields.Char("Référence du dossier", required=True, default="/")
    ref_bc_customer = fields.Char("Référence bon de commande client")
    opportunity_id = fields.Many2one('crm.lead', string='Opportunité', required=False,
                                     related='project_id.opportunity_id', store=True)
    project_name = fields.Char("Nom du projet", store=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)
    project_ref = fields.Char('Référence du projet', readonly=True, required=False)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', related="project_id.domaine_id", required=True)
    partner_id = fields.Many2one('res.partner', 'Client', required=True, index=True)
    date = fields.Date("Date", required=True)
    date_creation = fields.Date("Date de création", required=True)
    date_start_project = fields.Date("date début projet", required=True)
    date_end_project = fields.Date("Date fin projet", required=False)
    payment_term_id = fields.Many2one('account.payment.term', "Conditions de paiement", store=True)
    in_ids = fields.One2many('sale.order', 'dossier_id', "Bons de commande clients", required=False)
    sale_count = fields.Integer(string='# de BCs', compute='_get_all_count', readonly=True)
    in_invoice_ids = fields.One2many('account.move', 'dossier_id', "Factures clients", required=False, domain=[('move_type', '=', 'out_invoice')])
    out_invoice_ids = fields.One2many('account.move', 'dossier_id', "Factures Fournisseurs", required=False, domain=[('move_type', '=', 'in_invoice')])
    invoice_count = fields.Integer(string='# de Factures clients', compute='_get_all_count', readonly=True)
    out_ids = fields.One2many('purchase.order', 'dossier_id', "Achats fournisseurs", required=False)
    disbursement_ids = fields.One2many("account.disbursement", "dossier_id", "Décaissements")
    disbursement_count = fields.Integer("N° decaissements", compute='_get_all_count')
    purchase_count = fields.Integer(string="# d'Achats", compute='_get_all_count', readonly=True)
    pinvoice_count = fields.Integer(string="# de Factures d'achats", compute='_get_all_count', readonly=True)
    amount_business_provisoire = fields.Float("CA provisoire", compute=_compute_all_amount)
    amount_ca_definitive = fields.Float("CA définitif", compute=_compute_all_amount)
    backlog = fields.Float("Backlog", compute='_compute_all_amount', store=False)
    depense_stock = fields.Float("Depenses Stock", compute='_compute_stock_depense', store=False)
    other_depense = fields.Float("Autres dépenses", compute=_compute_all_amount)
    depense_provisoire = fields.Float("Dépenses provisoires", compute=_compute_all_amount)
    depense_definitive = fields.Float("Dépenses Définitives", compute=_compute_all_amount)
    marge_provisoire = fields.Float("Marge provisoire", compute=_compute_all_amount)
    perc_marge_provisoire = fields.Float("% Marge provisoire", compute=_compute_all_amount)
    marge_definitive = fields.Float("Marge Définitive", compute=_compute_all_amount)
    perc_marge_definitive = fields.Float("% Marge Définitive", compute=_compute_all_amount)
    marge_previsionnelle = fields.Float("Marge Prévisionnelle", compute="get_marge_previsionnelle",
                                        store=True)
    perc_marge_previsionnelle = fields.Float("% Marge Prévisionnelle", compute="get_marge_previsionnelle",
                                             store=True)
    user_id = fields.Many2one("res.users", "Responsable, ", required=False)
    company_id = fields.Many2one('res.company', 'Company',
                                 default=lambda self: self.env['res.company']._company_default_get('sale.order'))
    team_id = fields.Many2one('crm.team', 'Sales Channel', change_default=True, default=_get_default_team,
                              oldname='section_id')
    state = fields.Selection([('draft', 'Brouillon'), ('confirmed', 'Confirmé'), ('done', 'Clôturé'), ('cancel', 'Annuler')],
                             default='draft', string="État")
    currency_id = fields.Many2one("res.currency", related='company_id.currency_id', string="Dévise", readonly=True,
                                  required=True)
    amount_received = fields.Float("Montant payé", compute=_compute_all_amount)
    amount_to_cash = fields.Float("Montant à payer", compute=_compute_all_amount)
    amount_po_paid = fields.Float("Montant fournisseurs payés", compute=_compute_all_amount)
    amount_po_to_cash = fields.Float("Reste fournisseur à payer", compute=_compute_all_amount)
    saler_id = fields.Many2one("res.users", "Commercial(e)", required=False)
    employee_saler_id = fields.Many2one("hr.employee", 'Commercial(e)', required=False)
    av_saler_id = fields.Many2one('hr.employee', 'Avant-Vente', required=False)
    saler_manager_id = fields.Many2one('res.users', 'Manager des ventes', required=False)
    employee_saler_manager_id = fields.Many2one("hr.employee", "Commission Manager", required=False)
    committee_ids = fields.One2many("committee.sale.management", "dossier_id", "Les commissions commerciales")
    type_marge_id = fields.Many2one('type.marge_management', 'Type de marge', required=False, compute='_get_type_marge',
                                    store=False)
    rest_a_facture = fields.Boolean("Reste à facturer")
    reste_a_encaisser = fields.Boolean("Rester à encaisser")
    da_count = fields.Integer("Nombre de demandes d'achat", compute='_get_all_count', readonly=True)
    da_ids = fields.One2many("purchase.requisition", "dossier_id", "Demandes d'achat")

    def action_view_purchase_requisition(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("purchase_requisition.action_purchase_requisition_list")
        action['domain'] = [('dossier_id', 'in', self.ids)]
        return action

    def action_view_account_disbursement(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("account_disbursement.action_account_disbursement")
        action['domain'] = [('dossier_id', 'in', self.ids)]
        return action

    def action_view_move_in_invoice(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("account.action_move_in_invoice_type")
        action['domain'] = [('dossier_id', 'in', self.ids),('move_type', '=', 'in_invoice')]
        #action['context'] = {'default_move_type': 'in_invoice', 'display_account_trust': True}
        return action

    def action_view_move_out_invoice(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("account.action_move_out_invoice_type")
        action['domain'] = [('dossier_id', 'in', self.ids),('move_type', '=', 'out_invoice')]
        return action

    def action_view_sale(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("sale.action_orders")
        action['domain'] = [('dossier_id', 'in', self.ids)]
        return action

    def action_view_purchase(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("purchase.purchase_form_action")
        action['domain'] = [('dossier_id', 'in', self.ids)]
        return action

    def get_marge_previsionnelle(self):
        for dc in self:
            if dc.opportunity_id:
                sale_orders = dc.opportunity_id.order_ids.filtered_domain(self.env['crm.lead']._get_lead_sale_order_domain())
                _logger.warning("Nous sommes dans la fonction get_marge_previsionnelle")
                _logger.warning(sale_orders)
                _logger.warning("Voici la/les Ventes")
                if sale_orders:
                    dc.marge_previsionnelle =  sum([order.margin_currency for order in sale_orders])
                    _logger.warning(f"Voici la marge previ {dc.marge_previsionnelle }")
                    dc.perc_marge_previsionnelle =sum([order.margin_percent for order in sale_orders]) * 100
                    _logger.warning(f"Voici le perc de marge previ {dc.perc_marge_previsionnelle}")
            else:
                dc.marge_previsionnelle = 0
                dc.perc_marge_previsionnelle = 0

    def _get_type_marge(self):
        type_marge_obj = self.env['type.marge_management']
        this_date = fields.Datetime.now()
        # print(this_date)
        marge = False
        for dc in self:
            type_marges = type_marge_obj.search([('marge_min', '<=', dc.perc_marge_definitive),
                                                 ('marge_max', '>=', dc.perc_marge_definitive)])
            if type_marges:
                for type_marge in type_marges:
                    if type_marge.date_end:
                        if dc.date >= type_marge.date_start and dc.date <= type_marge.date_end:
                            dc.type_marge_id = type_marge
                    else:
                        type_marges.search([('date_start', '<=', dc.date)], order='date_start desc', limit=1)
                        if type_marge:
                            dc.type_marge_id = type_marge
            else:
                dc.type_marge_id = False

    def _get_invoicing_infos(self):
        for dc in self:
            a_facture = 0
            e_encaisse = dc.amount_ca_definitive - dc.amount_received
            dc.rest_a_facture = False
            dc.reste_a_encaisser = False
            if dc.backlog != 0:
                dc.rest_a_facture = True
            if e_encaisse != 0:
                dc.reste_a_encaisser = True


class CommitteeSaleManagement(models.Model):
    _name = "committee.sale.management"
    _description = "Committee Sale Management"

    beneficiaire_id = fields.Many2one("hr.employee", "Bénéficiaire", required=False)
    committee_total = fields.Integer("Total commission")
    committee_paid = fields.Integer("Total commission payée")
    committee_payable = fields.Integer("Commission à payer")
    dossier_id = fields.Many2one("business.case", "Dossier Commercial", required=True)
    date = fields.Datetime("Date", store=True)
    company_id = fields.Many2one('res.company', 'Société', related='dossier_id.company_id', store=True)
    project_name = fields.Text("Nom du projet", store=True)


class TypeMargeManagement(models.Model):
    _name = "type.marge_management"
    _description = "gestion des marges"

    name = fields.Char("Désignation", required=True)
    marge_min = fields.Float("Marge Min")
    marge_max = fields.Float("Marge max")
    description = fields.Text("Description")
    active = fields.Boolean("Actif(ve)", default=True)
    company_id = fields.Many2one("res.company", "Société", required=False)
    date_start = fields.Date("Date de début", required=True)
    date_end = fields.Date("Date de fin")

