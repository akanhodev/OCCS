# models/helpdesk_service.py

from odoo import models, fields, api, _

class HelpdeskReason(models.Model):
    _name = 'helpdesk.reason'
    _description = 'Motifs SAV'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'service_id, sequence, name'

    name = fields.Char(
        string='Motif',
        required=True,
        tracking=True,
    )

    category = fields.Selection([('reclamation', "Réclamation Technique"), ('operation', "Opération")],
                                "Catégorie", default="reclamation", required=True)
    sequence = fields.Integer(default=10)
    service_id = fields.Many2one(
        'helpdesk.service',
        string='Service associé',
        required=True,
        tracking=True,
    )

    description = fields.Text(
        string='Description',
        tracking=True,
    )

    priority = fields.Selection([
        ('0', 'Basse'),
        ('1', 'Moyenne'),
        ('2', 'Haute'),
        ('3', 'Critique')
    ], string='Priorité par défaut', default='1', tracking=True)

    active = fields.Boolean(
        default=True,
        tracking=True,
    )
    partent_id = fields.Many2one("helpdesk.reason", "Motif parent", required=False, tracking=True)
    team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe par défaut',
        tracking=True,
    )

    gravity = fields.Selection([('24', "24H"), ('48', "48H"), ('72', "72H")],
                               string="Gravité",  required=True)

    complexity = fields.Selection([('simple', "Simple"), ('semi', "Semi Complexe"),
                                   ('complexe', "Complexe")], "Compexité", required=True,
                                  default='simple')