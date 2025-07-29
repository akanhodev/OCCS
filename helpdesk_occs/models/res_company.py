from odoo import fields, models, api, _


class ModelName(models.Model):
    _inherit = 'res.company'
    _description = 'Description'

    #team_helpdesk_id = fields.Many2one('helpdesk.team', string='Team Helpdesk', required=False)
