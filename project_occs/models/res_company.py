# -*- coding: utf-8 -*-
from odoo import models, fields

class ResCompany(models.Model):
    _inherit = 'res.company'

    project_template_ose_id = fields.Many2one(
        'project.project',
        string="Template de projet par défaut OSE",
        domain=[('active', '=', False)],
        help="Projet modèle utilisé comme template par défaut pour les ventes de services OSE."
    )