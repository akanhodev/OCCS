from odoo import fields, models, api


class Project_project(models.Model):
    _inherit = 'project.project'

    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)

