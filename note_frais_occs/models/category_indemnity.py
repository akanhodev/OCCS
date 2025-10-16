# -*- coding: utf-8 -*-
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models

class CategoryIndemnity(models.Model):
    _name = 'category.indemnity'
    _rec_name = 'emploi_category_id'

    emploi_category_id = fields.Many2one("hr.contract.category", string="Emploi/Catégorie")
    type_destination = fields.Selection([
        ('local', "Côte d'ivoire"),
        ('non_local', "Étranger"),
    ], "Destination")
    lines_ids = fields.One2many("category.indemnity.line", "category_indemnity_id", "Ligne Indemnité", copy=True)
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Devise', default=lambda self: self.env.user.company_id.currency_id.id)
    taux = fields.Float("Taux (%)", default=1, digits=(12, 3))

class CategoryIndemnityLine(models.Model):
    _name = 'category.indemnity.line'

    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    category_indemnity_id = fields.Many2one("category.indemnity")
    currency_id = fields.Many2one(related="category_indemnity_id.currency_id", store=True, tracking=True, string='Currency')

    amount = fields.Monetary("Montant", currency_field='currency_id')
    type_indemnity = fields.Selection([
        ('hebergement', 'Hébergement'),
        ('repas', "Repas"),
        ('transport', "Transport"),
    ], "Type")


class Indemnity(models.Model):
    _name = 'indemnity.indemnity'

    name = fields.Char("Nom")
    type_indemnity = fields.Selection([
        ('hebergement', 'Hébergement'),
        ('repas', "Repas"),
        ('transport', "Transport"),
    ], "Type")
