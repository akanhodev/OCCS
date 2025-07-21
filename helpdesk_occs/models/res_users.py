from odoo import fields, models, api


class ResUsers(models.Model):
    _inherit = 'res.users'

    #helpdesk_team_id = fields.Many2one('helpdesk.team', string='Helpdesk Team')
