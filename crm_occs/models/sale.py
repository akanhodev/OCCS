#-*- coding:utf-8 -*-


from odoo import api, fields, models, _, SUPERUSER_ID
from odoo.http import request

from odoo.exceptions import ValidationError, UserError, AccessError

import logging
_logger = logging.getLogger(__name__)


class SaleOrderMarginValidation(models.Model):
    _name = "sale.order.margin_validation"
    _description = "Validation according the margin"
    _rec_name = "model_id"

    name = fields.Char("Libelle", required=True, default="Validation Manager")
    model_id = fields.Many2one("ir.model", "Modèle", required=False )
    model = fields.Char("Model", related="model_id.model", default="sale.order")
    mails_ids = fields.Many2many("mail.template", string="Emails")
    time_to_validate = fields.Integer("Temps pour valider(Heure)", default=2)
    time_to_notify = fields.Integer("Frequence de notification", default=2)
    type_time = fields.Selection([('days', "jour(s)"),('hours', "Heure(s)"),('minutes', "Minutes")], default="hours",
                                 string="Type de frequence")
    group_ids = fields.Many2many('res.groups', 'stage_notifactin_group_real', 'stage_id', 'group_id' ,string='Groupe')
    company_id = fields.Many2one('res.company', string="Société", default=lambda self: self.env.company.id)
    min_margin = fields.Float("Marge Min")
    max_margin = fields.Float("Marge Max")
    state_code = fields.Selection([('manager', "En attente de validation Manager"),
                                    ('smanager', "En attente de validation du Senior Manager"),
                                    ('director', "En attente de validation du Directeur"),
                                   ('attente_client', "En attente de retour client"),
                                   ('sale_approved', "Approuvé")], default='manager',
                                  string="Status")

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    title_sale = fields.Char("Titre", required=False)
    other_expenses = fields.Monetary(string="Autres depenses", store=True, tracking=5)
    expense_indirect = fields.Monetary(string="Charges indirectes", store=True, tracking=5)
    state = fields.Selection(selection_add=[('expert', "En attente de validation Expert(e)"),
                                            ('manager', "En attente de validation Manager"),
                                            ('senior', "En attente de validation du Senior Manager"),
                                            ('director_operation', "En attente de validation Directeur(trie) Opérations"),
                                            ('president', "En attente de validation du Président"),
                                            ('sale_approved', "Approuvé"), ('rejected', 'Rejeter')])
    stage_id = fields.Many2one("sale.order.margin_validation", "Etape de Validation", required=False)
    margin = fields.Monetary("Margin", compute='_compute_margin', store=True)
    margin_percent = fields.Float("Margie (%)", compute='_compute_margin', store=True, group_operator="avg")
    deposit_required = fields.Boolean("Acompte obligatoire", default=False)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", related="partner_id.segmentation_id")
    flow_id = fields.Many2one("workflow.model", "Workflow", required=False, compute="_get_workflow_validation")
    final_state = fields.Boolean("Etat final", default=False, copy=False)
    garantie = fields.Char("Garantie")
    delai_livraison = fields.Char("Delai de livraison")
    check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    rejection_reason = fields.Text('Motif du rejet', required=False)
    date_reject = fields.Datetime("Date de rejet")
    rejected_by = fields.Many2one("res.users", "Rejeté par")
    perc_accompte = fields.Float("% acompte", default=30)
    record_url = fields.Char("URL", compute='_compute_record_url')
    type_of_offer = fields.Selection([('ose', "OSE"), ('osm', 'OSM')], default=False, string="Type d'offre")
    amount_untaxed_currency = fields.Float("Montant HT en XOF", required=False, compute='_compute_amount_currency',
                                           store=True)
    margin_currency = fields.Float("Marge HT en XOF", required=False, compute='_compute_amount_currency',
                                           store=False)
    objet = fields.Text("Objet")

    def _compute_amount_currency(self):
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
            maring = order.pricelist_id.currency_id._convert(
                order.margin,
                order.company_id.currency_id,
                order.company_id,
                order.date_order or fields.Date.today()
            )
            order.margin_currency = maring

    @api.model
    def _compute_record_url(self):
        """ This method is called for computed current record url.
        Returns: Current record url
        """
        menu = self.env.ref('sale.sale_menu_root')
        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
        base_url += '/web#id=%d&view_type=form&model=%s&menu_id=%s' % (self.id, self._name, menu.id)
        self.record_url = base_url

    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            amount_ht = res.amount_untaxed
            if res.pricelist_id.currency_id:
                if res.pricelist_id.currency_id != res.company_id.currency_id:
                    amount_ht = res.company_id.currency_id._convert(
                        max(amount_ht, 0),
                        self.company_id.currency_id,
                        self.company_id,
                        fields.Date.context_today(self)
                    )
            workflow = wrkflw_obj.search([('model_id.model', '=', self._name), ('active', '=', True),
                                          ('minimum_amount', '<=', amount_ht),
                                          ('maximum_amount', '>=', amount_ht)], limit=1)
            res.flow_id = workflow

    @api.model_create_multi
    def create(self, vals_list):
        return super(SaleOrder, self).create(vals_list)

    def write(self, vals):
        _logger.warning(vals)
        return super(SaleOrder, self).write(vals)

    @api.depends('order_line.margin', 'amount_untaxed', 'other_expenses', 'expense_indirect')
    def _compute_margin(self):
        if not all(self._ids):
            for order in self:
                order.margin = sum(order.order_line.mapped('margin')) - (order.other_expenses + order.expense_indirect)
                order.margin_percent = order.amount_untaxed and order.margin / order.amount_untaxed
        else:
            # On batch records recomputation (e.g. at install), compute the margins
            # with a single read_group query for better performance.
            # This isn't done in an onchange environment because (part of) the data
            # may not be stored in database (new records or unsaved modifications).
            grouped_order_lines_data = self.env['sale.order.line']._read_group(
                [
                    ('order_id', 'in', self.ids),
                ], ['order_id'], ['margin:sum'])
            mapped_data = {order.id: margin for order, margin in grouped_order_lines_data}
            _logger.warning(mapped_data)
            for order in self:
                order.margin = mapped_data.get(order.id, 0.0) - (order.other_expenses + order.expense_indirect)
                order.margin_percent = order.amount_untaxed and order.margin / order.amount_untaxed

    def has_check_access_rights(self, stage_groups):
        my_groups = self.env.user.groups_id.ids
        is_group_exist = False
        for item in stage_groups:
            if item in my_groups:
                is_group_exist = True
                break
        return is_group_exist

    def _can_state_be_confirmed(self):
        self.ensure_one()
        return self.state in {'draft', 'sent', 'sale_approved'}

    def action_confirm_sale(self):
        """ Confirm the given quotation(s) and set their confirmation date.

        If the corresponding setting is enabled, also locks the Sale Order.

        :return: True
        :rtype: bool
        :raise: UserError if trying to confirm cancelled SO's
        """

        if not all(order._can_state_be_confirmed() for order in self):
            raise UserError(_(
                "The following orders are not in a state requiring confirmation: %s",
                ", ".join(self.mapped('display_name')),
            ))

        self.order_line._validate_analytic_distribution()

        for order in self:
            order.validate_taxes_on_sales_order()
            if order.partner_id in order.message_partner_ids:
                continue
            order.message_subscribe([order.partner_id.id])

        self.write(self._prepare_confirmation_values())

        # Context key 'default_name' is sometimes propagated up to here.
        # We don't need it and it creates issues in the creation of linked records.
        context = self._context.copy()
        context.pop('default_name', None)

        self.with_context(context)._can_state_be_confirmed()

        self.filtered(lambda so: so._should_be_locked()).action_lock()

        return True

    def _manage_notification(self, template):
        _logger.warning("En train d'envoyer le mail")
        notif = {
            'res_model': self._name,
            'res_id': self.id,
            'template_id': template.id
        }
        try:
            _logger.warning("Template a voir")
            template.sudo().send_mail(self.id, force_send=True)
            _logger.warning(template.attachment_ids)
            notif['statut'] = True
        except:
            _logger.warning("erreur lors de l'envoi")
            notif['statut'] = False
        self.env['dmi.notification.replay'].create(notif)

    def action_send_to_margin_validation(self):
        margin_validation_obj = self.env["sale.order.margin_validation"]
        for rec in self:
            margin_percent = rec.margin_percent * 100
            _logger.warning(margin_percent)
            margin_validation = margin_validation_obj.search([('min_margin', "<=", margin_percent),
                                                              ('max_margin', ">=", margin_percent)])
            _logger.warning(margin_validation)
            if margin_validation:
                rec.stage_id = margin_validation
                rec.state = margin_validation.state_code
                if margin_validation.mails_ids:
                    for template in margin_validation.mails_ids:
                        rec._manage_notification(template)
            else:
                raise ValidationError("Aucun flux ne correspond a ce niveau de marge")
        return True

    def approve_quotation(self):
        self.ensure_one()
        has_access_rights = self.has_check_access_rights(self.stage_id.group_ids.ids)
        if not has_access_rights:
            raise ValidationError(
                "Vous n'avez pas les droits pour valider cette DMI. \n Veuillez contacter le SMC-IT SVP.")
        else:
            self.state = "sale_approved"

    def _can_be_confirmed(self):
        self.ensure_one()
        return self.state in {'draft', 'sent', 'expert', 'manager', 'director_operation', 'president', 'sale_approved'}

    def action_confirm(self):
        self.ensure_one()
        if self.deposit_required and self.perc_accompte != 0:
            payment_inv = self.env['sale.advance.payment.inv'].create({
                'advance_payment_method': 'percentage',
                'amount': self.perc_accompte,
                'sale_order_ids': self.ids
            })
            if payment_inv:
                payment_inv.create_invoices()
        super().action_confirm()

    def submit_to_validate(self):
        for res in self:
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', res.id)])
            if attachments:
                if res.type_of_offer == 'ose':
                    res.state = 'sale_approved'
                else:
                    if self.env.user.has_group('sales_team.group_sale_manager'):
                        res.state = 'director_operation'
                    else:
                        res.state = 'senior'
            else:
                raise ValidationError("Les pièces jointes en obligatoires")

    def _check_validation(self):
        for res in self:
            _logger.warning(res.state)
            res.check_validation = True
            if res.state == 'draft' or res.type_of_offer == 'ose':
                res.check_validation = False
            else:
                transition = res.flow_id.get_transition(res.flow_id, res.state)
                if transition:
                    # Vérifier les groupes de l'utilisateur
                    user_groups_ids = self.env.user.groups_id.ids
                    if transition.allowed_groups and not any(group.id in user_groups_ids for group in transition.allowed_groups):
                        res.check_validation = False

    def validate_sale_and_submit(self):
        for res in self:
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', res.id)])
            if attachments:
                _logger.warning(res.state)
                transition = res.flow_id.get_transition(res.flow_id, res.state)
                if transition:
                    if transition.to_state.is_final:
                        res.action_lock()
                        res.action_confirm()
                    res.state = transition.to_state.code
                    res.final_state =  transition.to_state.is_final
                    if transition:
                        for template in transition.mail_template_ids:
                            res._manage_notification(template)
                else:
                    raise ValidationError("Aucune transition disponible")
            else:
                raise ValidationError("Les pièces jointes sont obligatoires")

    def _prepare_invoice(self):
        res = super(SaleOrder, self)._prepare_invoice()
        if self.objet:
            res['objet'] = self.objet
            res['origin'] = self.name
            res['domaine_id'] = self.domaine_id.id
        return res



