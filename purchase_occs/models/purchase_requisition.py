from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.requisition'

    project_id = fields.Many2one('project.project', string='Projet', required=False)
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False)
    user_id = fields.Many2one(
        'res.users', string='Purchase Representative',
        default=lambda self: self.env.company.purchase_manager_user_id, check_company=True)
    state = fields.Selection(selection_add=[('cg', "Contrôleur de gestion")], ondelete={'cg': 'set default'})

    def send_to_management_controller(self):
        for req in self:
            req.state = 'cg'

class PurchaseRequisitionLine(models.Model):
    _inherit = "purchase.requisition.line"

    project_id = fields.Many2one('project.project', string='Projet', required=False, related='requisition_id.project_id')
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False, related='requisition_id.domaine_id')
    nature_depense_id = fields.Many2one("nature.depense", "Nature de la dépense", required=False, related='requisition_id.nature_depense_id')
    product_category_id = fields.Many2one('product.category', "Catégorie CC3", required=False, related='product_id.categ_id')
    code_cc3 = fields.Char("Code CC3", required=False, related='product_category_id.code')
    #state = fields.Selection(selection_add=[('cg', 'Controleur de gestion')])

    def submit_for_validate(self):
        for res in self:
            res.state = "cg"