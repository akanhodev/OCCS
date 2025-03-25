#-*- coding:utf-8 -*-


from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    legal_status_id = fields.Many2one("legal.status", "Forme juridique", required=True)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", required=True)
    fiscal_center = fields.Char("Centre d'imposition", required=True)
    numero_rc = fields.Char("Registre de commerce", required=False)