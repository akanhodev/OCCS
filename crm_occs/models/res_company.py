#-*- coding:utf-8 -*-


from odoo import api, fields, models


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