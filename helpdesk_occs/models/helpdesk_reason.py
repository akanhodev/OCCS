# models/helpdesk_service.py

from odoo import models, fields, api, _

class HelpdeskReason(models.Model):
    _name = 'helpdesk.reason'
    _description = 'Motifs SAV'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'domaine_id, sequence, name'

    name = fields.Char(
        string='Motif',
        required=True,
        tracking=True,
    )

    category = fields.Selection([('reclamation', "Réclamation Technique"), ('operation', "Opération")],
                                "Catégorie", default="reclamation", required=True)
    sequence = fields.Integer(default=10)
    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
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
    niveau_impact = fields.Selection([('critique', "Critique"), ('majeur', "Majeur"), ('mineur', "Mineur")],
                                     string="Niveau d'impact", required=False, default='critique')

    active = fields.Boolean(
        default=True,
        tracking=True,
    )
    parent_id = fields.Many2one("helpdesk.reason", "Motif parent", required=False, tracking=True)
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
    offre_ict_id = fields.Many2one(
        'helpdesk.offre.ict',
        string='Offre ICT',
        tracking=True,
    )
    type_motif = fields.Selection([
        ('0', 'Motif'),
        ('1', 'Sous-motif'),
    ], string='Type motif', tracking=True)


class HelpdeskICT(models.Model):
    _name = 'helpdesk.offre.ict'

    name = fields.Char("Nom")
