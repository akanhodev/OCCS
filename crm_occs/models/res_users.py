from odoo import fields, models, api


class ResUsers(models.Model):
    _inherit = 'res.users'

    signature_user = fields.Binary("Signature Utilisateur")
