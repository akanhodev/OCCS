#-*- coding:utf-8 -*-

import logging

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.http import request

_logger = logging.getLogger(__name__)


class ProjectProjectType(models.Model):
    _name = "project.project.type"
    _description = "Project type managment"

    name = fields.Char("Libelle", required=True)
    description = fields.Text("Description", required=False)


class ProjectTaskType(models.Model):
    _inherit="project.task.type"

    is_default = fields.Boolean("Etape par default", default=False)


class ProjectProject(models.Model):
    _inherit = "project.project"
    _rec_name = "reference"

    saler_user_id = fields.Many2one("res.users", "commercial(e)", required=False)
    sale_order_id = fields.Many2one("sale.order","Commande client Associee", required=False)
    sale_order_ids = fields.Many2many(
        'sale.order')
    opportunity_id = fields.Many2one("crm.lead", "Opportunité", required=False)
    date_recept = fields.Date("Date de reception", required=False)
    date_pv = fields.Date("Date PV")
    partner_id = fields.Many2one("res.partner", "Client", required=False)
    reference = fields.Char("REF", required=True, default="New")
    ca_sale = fields.Float("CA HT", required=True, compute="_get_all_amount", store=True)
    sale_margin = fields.Float("EBITDA", required=True, compute="_get_all_amount", store=True)
    service_charge = fields.Float("Charge HT", required=True, compute="_get_all_amount", store=True)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", required=False)
    project_type_id = fields.Many2one("project.project.type", "Type de projet", required=False)
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        compute='_compute_currency_id',
        store=True,
        precompute=True,
        ondelete='restrict'
    )
    invoice_amount_total = fields.Float(compute='_get_invoiced', string="Somme des factures",
                                           help="Montant HT confirmes")
    invoice_count = fields.Integer(string="Invoice Count", compute='_get_invoiced')
    invoice_ids = fields.Many2many(comodel_name='account.move', string="Invoices", compute='_get_invoiced',
                                   copy=False)
    assignment_date = fields.Date("Date d'affectation", required=False)
    consultation_prix_ids = fields.One2many("consultation.prix", "project_id", "Les consultations de prix")
    technical_offer = fields.Binary("Dossier technique", attachment=True)
    ebitda_file = fields.Binary("EBITDA", attachment=True)
    projet_risque = fields.Selection([('oui', 'Oui'), ('non', 'Non')], string="Projet à risque", default='non')
    type_of_offer = fields.Selection([('ose', "OSE"), ('osm', 'OSM')], default=False, string="Type d'offre")
    email_to = fields.Char('Email', help="Email to")
    email_cc = fields.Char('Email', help="Email cc")
    record_url = fields.Char("Link", compute='get_url_direct_link')

    def send_notification(self, email_id, res_id, context=None):
        template_id = self.env['ir.model.data'].check_object_reference('project_occs', email_id)
        try:
            mail_templ = self.env['mail.template'].browse(template_id[1])
            mail_templ.send_mail(res_id=res_id, force_send=True)
            return True
        except:
            return False

    @api.model
    def get_url_direct_link(self):
        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
        base_url += '/web#id=%d&view_type=form&model=%s' % (self.id, self._name)
        if base_url:
            # self.url_link = base_url
            self.write({'record_url': base_url})
            return base_url
        else:
            self.write({'record_url': '#'})
            return '#'

    def _get_all_amount(self):
        for project in self:
            ca = sale_margin = service_charge = 0
            orders = project.sale_order_ids if project.sale_order_ids else project.opportunity_id.order_ids
            if orders:
                ca = sum(order.amount_untaxed for order in orders.filtered(lambda o: o.state == 'sale'))
                service_charge = sum(order.other_expenses + order.expense_indirect for order in orders.filtered(lambda o: o.state == 'sale'))
                sale_margin = sum(order.margin for order in orders.filtered(lambda o: o.state == 'sale'))
            project.ca_sale = ca
            project.sale_margin = sale_margin
            project.service_charge = service_charge

    def _compute_all_residuel_amount(self):
        for project in self:
            sales = self.env["sale.order"].search([("project_id", "=", project.id)])
            return True


    def _compute_currency_id(self):
        for res in self:
            res.currency_id = res.sale_order_id.pricelist_id.currency_id or res.sale_order_id.company_id.currency_id or self.env.company.currency_id


    @api.depends('sale_order_id')
    def _get_invoiced(self):
        # The invoice_ids are obtained thanks to the invoice lines of the SO
        # lines, and we also search for possible refunds created directly from
        # existing invoices. This is necessary since such a refund is not
        # directly linked to the SO.
        for res in self:
            company_currency = res.sale_order_id.currency_id or self.env.company.currency_id
            invoices = res.sale_order_id.order_line.invoice_lines.move_id.filtered(
                lambda r: r.move_type in ('out_invoice', 'out_refund'))
            res.invoice_amount_total = sum(
                inv.currency_id._convert(
                    inv.amount_untaxed, company_currency, inv.company_id, fields.Date.today()
                )
                for inv in invoices
            )
            res.invoice_ids = invoices
            res.invoice_count = len(invoices) if invoices else 0

    def action_view_invoice(self):
        self.ensure_one()
        return True

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'company_id' in vals:
                self = self.with_company(vals['company_id'])
            if vals.get('reference', _("New")) == _("New"):
                seq_date = fields.Datetime.context_timestamp(
                    self, fields.Datetime.to_datetime(vals['date_recept'])
                ) if 'date_recept' in vals else None
                vals['reference'] = self.env['ir.sequence'].next_by_code(
                    'project.project', sequence_date=seq_date) or _("New")
        return super().create(vals_list)

    def _create_task_with_stage(self, item, stage, parent=False):
        """Creates a new project task with stage for the given item and attaches it to
        the current project.
        Args:
            item (models.Model): project task
            parent (int): id of parent project task
        """
        task_state = self.env["project.task.type"].search([('is_default', '=', True)], limit=1)
        _logger.warning(task_state.name)
        checklists = []
        task = self.env['project.task'].sudo().create({
            'project_id': self.id,
            'name': item.name,
            # 'parent_id': parent,
            'stage_id': task_state.id,
            'description': item.description,
            'state': '01_in_progress'
            # 'checklist_ids': checklists
        })
        if task:
            if item.template_task_list_ids:
                for chkl in item.template_task_list_ids:
                    self.env['project.task.checklist'].sudo().create({
                        'sequence': chkl.sequence,
                        'name': chkl.name,
                        'description': chkl.description,
                        'task_id': task.id
                    })

    def write(self, vals):
        stage_id = vals.get('stage_id')
        if stage_id:
            _logger.warning(vals.get('stage_id'))
            self.get_task_stage(vals.get('stage_id'))
        return super(ProjectProject, self).write(vals)

    def get_task_stage(self, stage_id):
        tsakt_obj = self.env["project.project.task_template"]
        _logger.warning("Stage change")
        for res in self:
            task_templates = tsakt_obj.search([('stage_id', '=', stage_id)])
            _logger.warning(task_templates)
            if task_templates:
                for temp in task_templates:
                    self._create_task_with_stage(temp, stage_id )




class ProjectStage(models.Model):
    _inherit = "project.project.stage"

    next_stage_id =  fields.Many2one("project.project.stage", "Etape suivante", required=False)
    template_task_ids = fields.One2many("project.project.task_template", "stage_id", "Les Taches liees aux etapes")


class ProjectTask(models.Model):
    _inherit="project.task"

    checklist_ids = fields.One2many("project.task.checklist", "task_id", "CheckLists")


class ProjectTaskCheckList(models.Model):
    _name = "project.task.checklist"
    _description = "CheckList des taches"

    name = fields.Char(string="Que faut-il faire à ce stade ?", required=True)
    description = fields.Text(string="Notes")
    task_id = fields.Many2one("project.task", string="Étape CRM", required=True)
    should_be_reset = fields.Boolean(
        string="Non enregistré",
        help="Si cette case est cochée à chaque fois qu'une opportunité est réinitialisée à cette étape, \
            ce point de contrôle doit être confirmé, qu'il ait été confirmé auparavant ou non.",
    )
    is_done = fields.Boolean("Traiter", default=False)
    sequence = fields.Integer(string="Sequence")
