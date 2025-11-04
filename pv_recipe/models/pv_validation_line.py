# -*- coding: utf-8 -*-
from odoo import models, fields, api

class PVValidationLine(models.Model):
    _name = 'pv.validation.line'
    _description = 'Ligne de Traçabilité de Validation PV'
    _order = 'date desc'

    pv_recipe_id = fields.Many2one(
        'pv.recipe',
        string='PV de Recette',
        required=True,
        ondelete='cascade'
    )
    type_pv = fields.Selection(
       related='pv_recipe_id.type_pv',
       string='Type de PV',
       store=True,  # ← Essentiel !
       readonly=True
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
        ('cloturer', 'Clôture'),
        ('signer', 'Signature Client')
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
    
    state_from_client = fields.Selection([
        ('brouillon', 'Brouillon'),
        ('soumis', 'Soumis'),
        ('valide_manager', 'Validé Manager Projets'),
        ('valide_senior', 'Validé Senior Manager'),
        ('valide_facturation', 'Validé Facturation'),
        ('valide_signe', 'Signé'),
        ('cloture', 'Clôturé'),
        ('rejete', 'Rejeté')
    ],  string='État Précédent')
    
    commentaire = fields.Text(
        string='Commentaire'
    )
    