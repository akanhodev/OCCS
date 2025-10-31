# -*- coding: utf-8 -*-
from odoo import models, fields, api

class PVValidationLine(models.Model):
    _name = 'pv.validation.line'
    _description = 'Ligne de Traçabilité de Validation PV'
    _order = 'date desc'

    pv_id = fields.Many2one(
        'pv.fournisseur',
        string='PV Fournisseur',
        required=True,
        ondelete='cascade'
    )
    
    user_id = fields.Many2one(
        'res.users',
        string='Utilisateur',
        required=True
    )
    
    date = fields.Datetime(
        string='Date',
        required=True,
        default=fields.Datetime.now
    )
    
    action = fields.Selection([
        ('soumettre', 'Soumission'),
        ('valider', 'Validation'),
        ('rejeter', 'Rejet'),
        ('remettre_brouillon', 'Remise en brouillon'),
        ('cloturer', 'Clôture')
    ], string='Action', required=True)
    
    state_from = fields.Selection([
        ('brouillon', 'Brouillon'),
        ('soumis', 'Soumis'),
        ('valide_manager', 'Validé Manager Projets'),
        ('valide_senior', 'Validé Senior Manager'),
        ('valide_achat', 'Validé Achats'),
        ('cloture', 'Clôturé'),
        ('rejete', 'Rejeté')
    ], string='État Précédent')
    
    commentaire = fields.Text(
        string='Commentaire'
    )