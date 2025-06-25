from odoo import fields, models, api


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    senior_manager_id = fields.Many2one('res.users', string='Senior Manager')
