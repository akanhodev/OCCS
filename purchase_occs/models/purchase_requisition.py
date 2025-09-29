from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)

PURCHASE_REQUISITION_NEW_STATES = [
    ('draft', 'Brouillon'),
    ('ongoing', 'Contrôleur de gestion'),
    ('in_progress', 'Confirmé'),
    ('open', 'Sélection des offres'),
    ('done', 'Clôturé'),
    ('rejected', 'Rejeté'),
    ('cancel', 'Annulé')
]

class PurchaseOrder(models.Model):
    _inherit = 'purchase.requisition'

    project_id = fields.Many2one('project.project', string='Projet', required=False)
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False)
    user_id = fields.Many2one(
        'res.users', string='Purchase Representative',
        default=lambda self: self.env.company.purchase_manager_user_id, check_company=True)
    state = fields.Selection(PURCHASE_REQUISITION_NEW_STATES,
                             'Status', tracking=True, required=True,
                             copy=False, default='draft')
    state_blanket_order = fields.Selection(PURCHASE_REQUISITION_NEW_STATES, compute='_set_state')
    flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    final_state = fields.Boolean("Etat final", default=False)
    check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    rejection_reason = fields.Text('Motif du rejet', required=False)
    date_reject = fields.Datetime("Date de rejet")
    rejected_by = fields.Many2one("res.users", "Rejeté par")
    amount_total = fields.Float("Montant total", digits=(16, 2), compute="_compute_amount_total")

    def _compute_amount_total(self):
        for purchase in self:
            purchase.amount_total = sum(l.amount_total for l in purchase.line_ids)

    @api.depends('state')
    def _set_state(self):
        for requisition in self:
            requisition.state_blanket_order = requisition.state

    def action_in_progress(self):
        self.ensure_one()
        attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', self.id)])
        if attachments:
            if not self.line_ids:
                raise UserError(_("You cannot confirm agreement '%s' because there is no product line.", self.name))
            if self.type_id.quantity_copy == 'none' and self.vendor_id:
                for requisition_line in self.line_ids:
                    if requisition_line.price_unit <= 0.0:
                        raise UserError(_('You cannot confirm the blanket order without price.'))
                    if requisition_line.product_qty <= 0.0:
                        raise UserError(_('You cannot confirm the blanket order without quantity.'))
                    requisition_line.create_supplier_info()
            self.write({'state': 'ongoing'})
            # Set the sequence number regarding the requisition type
            if self.name == 'New':
                self.name = self.env['ir.sequence'].with_company(self.company_id).next_by_code('purchase.requisition.blanket.order')
        else:
            raise ValidationError("Les pièces jointes sont obligatoires")

    def _get_workflow_validation(self):
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            workflow = wrkflw_obj.search([('model_name', '=', self._name), ('active', '=', True)], limit=1)
            res.flow_id = workflow

    def _check_validation(self):
        for res in self:
            _logger.warning(res.state)
            res.check_validation = True
            transition = res.flow_id.get_transition(res.flow_id, res.state)
            if transition:
                # Vérifier les groupes de l'utilisateur
                user_groups_ids = self.env.user.groups_id.ids
                if transition.allowed_groups and not any(group.id in user_groups_ids for group in transition.allowed_groups):
                    res.check_validation = False

    def submit_to_validate(self):
        for res in self:
            _logger.warning(res.state)
            transition = res.flow_id.get_transition(res.flow_id, res.state)
            if transition:
                res.state = transition.to_state.code
                res.final_state =  transition.to_state.is_final
                if transition.send_email:
                    for template in transition.mail_template_ids:
                        res._manage_notification(template)
            else:
                raise ValidationError("Aucune transition disponible")

    def action_to_reject(self):
        self.ensure_one()
        #TODO : Add the notification to initiator
        return True


class PurchaseRequisitionLine(models.Model):
    _inherit = "purchase.requisition.line"

    project_id = fields.Many2one('project.project', string='Projet', required=False, related='requisition_id.project_id')
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False, related='requisition_id.domaine_id')
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False, related='requisition_id.nature_depense_id')
    product_category_id = fields.Many2one('product.category', "Catégorie CC3", required=False)
    code_cc3 = fields.Char("Code CC3", required=False, related='product_category_id.code')
    amount_total = fields.Float("Montant total", compute="_compute_amount_total")

    def _compute_amount_total(self):
        for res in self:
            res.amount_total = res.price_unit * res.product_qty

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.product_category_id = self.product_id.categ_id.id
        else:
            self.product_category_id = False
