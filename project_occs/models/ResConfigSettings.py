# -*- coding: utf-8 -*-
from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    project_template_ose_id = fields.Many2one(
        'project.project',
        string="Template de projet par défaut",
        #domain=[('active', '=', False)],
        related='company_id.project_template_ose_id',
        readonly=False,
        #default_model='project.project',
        #config_parameter='project_occs.default_project_template_id',
        help="Projet modèle utilisé comme template par défaut pour les ventes de services."
    )
