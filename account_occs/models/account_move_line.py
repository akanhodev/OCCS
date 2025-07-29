from odoo import fields, models, api


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    nature_id = fields.Many2one(related='move_id.nature_id', string="Type", store=True)
    domaine_id = fields.Many2one(related='move_id.domaine_id', string='Domaine', store=True)
    project_id = fields.Many2one(related='move_id.project_id', string='Projet',store=True)


