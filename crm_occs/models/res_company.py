#-*- coding:utf-8 -*-


from odoo import api, fields, models, _


class ResCompany(models.Model):
    _inherit = "res.company"

    legal_status_id = fields.Many2one("legal.status", "Forme juridique", required=True)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", required=True)
    fiscal_center = fields.Char("Centre d'imposition", required=True)
    numero_rc = fields.Char("Registre de commerce", required=False)
    director_operation_id = fields.Many2one("res.users", "Director operation", required=True)
    president_id = fields.Many2one("res.users", "President", required=True)
    taux_ebitda = fields.Float("Taux EBITDA", required=True, default=10.6)
    signature_do = fields.Binary("Signature DO")
    signature_president = fields.Binary("Signature President")

    def compute_all_saving(self):
        for res in self:
            orders = self.env['purchase.order'].search([])
            if orders:
                for ord in orders:
                    if ord.amount_before_savings == 0:
                        ord.amount_before_savings = ord.amount_untaxed
                        marge_saving = ord.amount_before_savings - ord.amount_untaxed if ord.amount_before_savings > 0 else ord.amount_untaxed
                        ord.marge_saving = marge_saving
                        ord.perc_marge_saving = marge_saving / ord.amount_before_savings * 100 if ord.amount_before_savings > 0 else 0.0

    def compute_all_reference_projet(self):
        for res in self:
            projects = self.env['project.project'].search([], order='create_date')
            for proj in projects:
                ref = self.env['ir.sequence'].next_by_code(
                    'project.project', sequence_date=False) or _("New")
                if ref:
                    proj.reference = ref

    def compute_all_reference_partner(self):
        for res in self:
            partners = self.env['res.partner'].search([])
            for part in partners:
                if not part.company_registry:
                    ref = self.env['ir.sequence'].next_by_code(
                        'res.partner.seq', sequence_date=False)
                    part.company_registry = ref
                    part.ref = ref
