from odoo import fields, models, api


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    nature_id = fields.Many2one("nature.depense", "Type", related='move_id.nature_id', store=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', related='move_id.domaine_id', store=True)
    project_id = fields.Many2one('project.project', string='Projet', related='move_id.project_id', store=True)


