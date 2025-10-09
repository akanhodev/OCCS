from odoo import fields, models, api


class ResTrashValidation(models.Model):
    _name = 'res.trash.validation'
    _description = 'Corbeille de validation'

    name = fields.Char("Référence", required=True)
    res_model = fields.Char("Modèle", required=True)
    res_id = fields.Integer("ID", required=True)
    user_initiator_id = fields.Many2one('res.users', string='Utilisateur Initiator', required=True)
    group_validator_ids = fields.Many2many('res.groups', string='Groupes Validateurs')
    date_submit = fields.Datetime("Date de soumission", required=True)

    def action_open(self):
        return True