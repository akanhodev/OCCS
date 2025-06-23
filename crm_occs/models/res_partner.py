#-*- coding:utf-8 -*-


from odoo import api, fields, models



class legalStatus(models.Model):
    _name = "legal.status"
    _description = "Legal Status"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResSegmentation(models.Model):
    _name = "res.segmentation"
    _description = "Segmentation"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResRegimeImposition(models.Model):
    _name = "res.regime.imposition"
    _description = "Regime d'imposition"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    legal_status_id = fields.Many2one("legal.status", "Forme juridique", required=False)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", required=False)
    numero_rc = fields.Char("Registre de commerce", required=False)
    deposit_required = fields.Boolean("Acompte obligatoire", default=True)
    capital_social = fields.Float("Capital Social", required=True)
    regime_imposition_id = fields.Many2one("res.regime.imposition", "Regime d'imposition", required=False)

    @api.model
    def default_get(self, fields_list):
        vals = super().default_get(fields_list)
        reference = self.env['ir.sequence'].next_by_code('res.partner.seq')
        vals['company_registry'] = reference
        vals['ref'] = reference
        return vals

    _sql_constraints = [('name_unique', 'unique(company_type, vat, numero_rc, company_id)', 'Le Compte contribuale et Registre de commerce doivent être uniques.')]


