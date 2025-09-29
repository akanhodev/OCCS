from email.policy import default

from odoo import fields, models


class HelpdeskStage(models.Model):
    _inherit = 'helpdesk.stage'

    is_level2 = fields.Boolean(
        string="Stage Niveau 2",
        help="Cochez cette case si ce stage correspond au niveau 2 du support"
    )
    is_start = fields.Boolean("Est une étape de depart", default=False)
    is_in_progress = fields.Boolean("Est une étape en cours", default=False)
    is_in_hold = fields.Boolean("Est une étape en attente", default=False)
    is_close = fields.Boolean("Est une étape de clôture", default=False)
    is_cancel = fields.Boolean("Est une étape annulée", default=False)
    is_solved = fields.Boolean("Est une étape résolue", default=False)
    is_returned = fields.Boolean("Est une étape retournée", default=False)