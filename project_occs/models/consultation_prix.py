from odoo import fields, models, api


class ConsultationPrix(models.Model):
    _inherit = 'consultation.prix'

    project_id = fields.Many2one('project.project', string='Project')