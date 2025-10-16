# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models


class IntervalForfaisRepasDepart(models.Model):
    _name = 'forfais.repas.depart'

    heure_debut = fields.Float(string="Début Heures")
    heure_fin = fields.Float(string="Fin Heures")
    dejeuner = fields.Selection([
        ('yes', "Oui"),
        ('no', "Non"),
    ], "Déjeuner")
    diner = fields.Selection([
        ('yes', "Oui"),
        ('no', "Non"),
    ], "Diner")
    interval_id = fields.Many2one("interval.indemnity")


class IntervalForfaisRepasArrivee(models.Model):
    _name = 'forfais.repas.arrivee'

    heure_debut = fields.Float(string="Début Heures")
    heure_fin = fields.Float(string="Fin Heures")
    dejeuner = fields.Selection([
        ('yes', "Oui"),
        ('no', "Non"),
    ], "Déjeuner")
    diner = fields.Selection([
        ('yes', "Oui"),
        ('no', "Non"),
    ], "Diner")
    interval_id = fields.Many2one("interval.indemnity")


class IntervalIndemnity(models.Model):
    _name = 'interval.indemnity'

    name = fields.Char("Description")
    interval1 = fields.Integer(default=1)
    interval2 = fields.Integer(default=10)
    interval3 = fields.Integer(default=11)
    interval4 = fields.Integer(default=20)
    interval5 = fields.Integer(default=21)
    taux_100 = fields.Float(default=100)
    taux_75 = fields.Float(default=75)
    taux_50 = fields.Float(default=50)
    type_calcul = fields.Selection([
        ('percentage', "Pourcentage"),
        ('amount', "Montant"),
    ], "Type calcul")
    emploi_category_id = fields.Many2one("hr.contract.category" , string="Emploi/Catégorie")
    forfais_repas_depart_ids = fields.One2many("forfais.repas.depart", "interval_id", "Forfais repas départ", copy=True)
    forfais_repas_arrivee_ids = fields.One2many("forfais.repas.arrivee", "interval_id", "Forfais repas arrivée", copy=True)