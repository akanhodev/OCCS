from odoo import fields, models, api


class ModelName(models.Model):
    _inherit = 'res.partner'

    account_analytic_id = fields.Many2one('account.analytic.account', string='Analytic Account')
