# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty

class HistoriqueValidation(models.Model):
    _name = 'historique.validation'

    user_id = fields.Many2one('res.users', string="Utilisateur")
    date_validation = fields.Datetime(string="Date de validation")
    expense_sheet_id = fields.Many2one('hr.expense.sheet', string="Note de frais")
    state = fields.Selection(
        selection=[
            ('draft', 'À soumettre'),
            ('submit', 'Senior manager'),
            ('approve', 'Contrôleur'),
            ('d_opp', 'Directeur des opérations'),
            ('treso', "Trésorerie => Décaissement"),
            ('treso_no_avance', "Trésorerie => Décaissement"),
            ('compta', "Comptabilité"),
            ('compta_no_avance', "Comptabilité"),
            ('compta_no_avance_paiement', "Sortie de caisse enregistrée"),
            ('av_regul', 'En attente de régularisation'),
            ('is_remboursement_equal', 'Avance à régulariser'),
            ('is_remboursement_greater', 'Moins perçu'),
            ('is_remboursement_small', 'Trôp perçu'),
            ('trop_percu', 'Trôp perçu => Montant à retourner'),
            ('moins_percu', 'Moins perçu => Montant à rembourser'),
            ('piece_trop_moins_percu', 'Comptabilisé'),
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
            ('refused', 'Refusée'),
            ('cancel', 'Annulé')
        ],
        string="Status",
    )
