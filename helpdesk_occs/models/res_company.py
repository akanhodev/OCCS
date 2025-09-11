from odoo import fields, models, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    team_helpdesk_id = fields.Many2one('helpdesk.team', string='Team Helpdesk', required=False)
