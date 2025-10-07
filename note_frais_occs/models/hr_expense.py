# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging
_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _, Command
from odoo.exceptions import UserError, RedirectWarning, ValidationError
from odoo.http import request
from odoo.tools.misc import format_date, clean_context
from odoo.tools import email_split, float_repr, float_round, is_html_empty

class ResCompany(models.Model):
    _inherit = 'res.company'

    account_id = fields.Many2one("account.account", "Compte trop perçu")
    account_id2 = fields.Many2one("account.account", "Compte moins perçu")
    journal_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Journal trop perçu")
    journal_id2 = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Journal moins perçu")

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



class HrExpenseIndemnity(models.Model):
    _name = 'hr.expense.indemnity'
    _rec_name = "name"
    _inherit = ['mail.thread.main.attachment', 'mail.activity.mixin', 'analytic.mixin']
    _description = "Gestion des indemnités de mission"

    @api.model
    def _default_employee_id(self):
        employee = self.env.user.employee_id
        if not employee and not self.env.user.has_group('hr_expense.group_hr_expense_team_approver'):
            raise ValidationError(_('The current user has no related employee. Please, create one.'))
        return employee

    name = fields.Char("Description")
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    type_destination = fields.Selection([
        ('local', "Côte d'ivoire"),
        ('non_local', "Étranger"),
    ], "Destination")
    lines_ids = fields.One2many("hr.expense_indemnity.line", "hr_expense_indemnity_id", "Ligne Indemnité")
    date = fields.Date("Date")
    # Période mission
    date_from = fields.Datetime("Date et heure départ")
    date_to = fields.Datetime("Date et heure retour")
    # Date et heure de départ
    date_depart = fields.Date("Date départ")
    heure_depart = fields.Float("Heure départ")
    # Date et heure de retour
    date_retour = fields.Date("Date retour")
    heure_retour = fields.Float("Heure retour")
    company_id = fields.Many2one("res.company", "Société", default=lambda self: self.env.user.company_id.id)
    description = fields.Text("Note")
    state = fields.Selection([
        ('draft', "Brouillon"),
        ('done', "Validé"),
        ('ndf', "Note de frais"),
        ('cancel', "Annulé"),
    ], "État", default="draft")
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Initiateur",
        compute='_compute_employee_id', precompute=True, store=True, readonly=False,
        required=True,
        default=_default_employee_id,
        check_company=True,
        domain=[('filter_for_expense', '=', True)],
        tracking=True,
    )
    beneficiaire_id = fields.Many2one(comodel_name='hr.employee', string="Bénéficiaire")
    emploi_category_id = fields.Many2one("hr.contract.category", string="Emploi/Catégorie")
    note_frais_count = fields.Integer(string='Total', compute="_get_note_frais_count")
    montant = fields.Monetary("Montant", compute="_get_montant", store=True, precompute=True)
    nb_jours = fields.Integer("Nombre de jours", compute="_compute_nb_jours", store=True)
    country_id = fields.Many2one("res.country", "Pays")

    def _get_note_frais_count(self):
        for rec in self:
            expense_ids = self.env['hr.expense'].search([('indemnity_id', '=', rec.id)])
            rec.note_frais_count = len(expense_ids)

    @api.depends('company_id')
    def _compute_employee_id(self):
        if not self.env.context.get('default_employee_id'):
            for indemnity in self:
                indemnity.employee_id = self.env.user.with_company(indemnity.company_id).employee_id

    @api.onchange('beneficiaire_id')
    def _compute_beneficiaire_id(self):
        for rec in self:
            if rec.beneficiaire_id:
                rec.emploi_category_id =  rec.beneficiaire_id.emploi_category_id.id

    @api.depends('beneficiaire_id', 'emploi_category_id', 'type_destination')
    @api.onchange('beneficiaire_id', 'emploi_category_id', 'type_destination')
    def _get_lines_ids(self):
        for rec in self:
            if rec.emploi_category_id and rec.type_destination:
                indemnity_id = self.env['category.indemnity'].search([('emploi_category_id', '=', rec.emploi_category_id.id),
                                                                      ('type_destination', '=', 'local')], limit=1) if rec.type_destination == 'local' \
                    else self.env['category.indemnity'].search([('emploi_category_id', '=', rec.emploi_category_id.id),
                                                                      ('type_destination', '=', 'non_local')], limit=1)

                if indemnity_id and indemnity_id.lines_ids:
                    # Construire les lignes à créer
                    new_lines = [
                        (0, 0, {
                            'indemnity_id': line.indemnity_id.id,
                            'prix_unitaire': line.amount if indemnity_id.type_destination == 'local' else line.amount * indemnity_id.taux,
                        }) for line in indemnity_id.lines_ids
                    ]
                    # Remplacer toutes les lignes existantes
                    rec.lines_ids = [(5, 0, 0)] + new_lines

    @api.onchange('date_depart', 'date_retour', 'type_destination')
    def action_compute_line(self):
        for rec in self:
            if rec.date_depart and rec.date_retour:
                delta = rec.date_retour - rec.date_depart
                days = delta.days
                jour_total = max(days, 0)
                nuitees = jour_total
                indemnity_id = self.env['interval.indemnity'].search([('emploi_category_id', '=', rec.emploi_category_id.id)])
                if not indemnity_id:
                    raise UserError("Aucun interval.indemnity trouvé.")

                limit1 = indemnity_id.interval2
                limit2 = indemnity_id.interval4
                for line in rec.lines_ids:
                    base = line.prix_unitaire or 0.0
                    if line.indemnity_id.type_indemnity == 'hebergement':
                        palier_1 = min(nuitees, limit1)
                        palier_2 = min(max(nuitees - limit1, 0), limit2 - limit1)
                        palier_3 = max(nuitees - limit2, 0)
                        taux_100 = indemnity_id.taux_100 / 100
                        taux_75 = indemnity_id.taux_75 / 100
                        taux_50 = indemnity_id.taux_50 / 100
                        total = (
                                palier_1 * base * taux_100 +
                                palier_2 * base * taux_75 +
                                palier_3 * base * taux_50
                        )
                        line.nbre = jour_total
                        line.montant = total
                rec.action_generate_repas_lines()

    def action_generate_repas_lines(self):
        for rec in self:
            delta = rec.date_retour - rec.date_depart
            days = delta.days
            jours_total = days + 1
            jours_inter = max(jours_total - 2, 0)
            indemnity_id = self.env['interval.indemnity'].search([('emploi_category_id', '=', rec.emploi_category_id.id)])
            # Heure départ et retour
            heure_depart = rec.heure_depart
            heure_retour = rec.heure_retour
            # === Récupération de l’indemnité repas
            indemnity_repas = rec.lines_ids.filtered(lambda l: l.indemnity_id.type_indemnity == 'repas')
            indemnity = indemnity_repas[0].indemnity_id
            # Recupération des forfais repas
            forfais_repas_depart_ids = indemnity_id.mapped("forfais_repas_depart_ids")
            forfais_repas_arrivee_ids = indemnity_id.mapped("forfais_repas_arrivee_ids")
            # Recupération du prix unitaire repas
            prix_unitaire = indemnity_repas[0].prix_unitaire or 0.0
            repas_par_jour = prix_unitaire * 2
            # Supprimer uniquement les lignes "repas"
            repas_lines = rec.lines_ids.filtered(lambda l: l.indemnity_id.type_indemnity == 'repas')
            rec.lines_ids -= repas_lines  # Sans unlink direct
            # Calcul des repas pour les locaux
            if rec.type_destination == 'local':
                # Supprimer uniquement les lignes "repas"
                taux_100 = indemnity_id.taux_100 / 100
                taux_75 = indemnity_id.taux_75 / 100
                taux_50 = indemnity_id.taux_50 / 100
                # === Repas jour de départ ===
                for line in forfais_repas_depart_ids:
                    heure_debut = line.heure_debut
                    heure_fin = line.heure_fin
                    heure_debut_str = self.float_to_hour_min_str(heure_debut)
                    heure_fin_str = self.float_to_hour_min_str(heure_fin)
                    # initialisation du nombre de repas
                    nbre_repas = 0
                    if line.dejeuner == 'yes':
                        nbre_repas +=1
                    if line.diner == 'yes':
                        nbre_repas += 1
                    if self.is_heure_in_range(heure_depart, heure_debut, heure_fin):
                        montant = prix_unitaire * nbre_repas * taux_100
                        if nbre_repas:
                            rec.lines_ids = [(0, 0, {
                                'name': f"{nbre_repas} repas : heure de départ compris {heure_debut_str} <= {str(heure_depart)[:5]} <= {heure_fin_str}",
                                'prix_unitaire': prix_unitaire * taux_100,
                                'nbre': nbre_repas,
                                'montant': montant ,
                                'indemnity_id': indemnity.id,
                            })]
                # === Repas jour de retour ===
                for line in forfais_repas_arrivee_ids:
                    heure_debut = line.heure_debut
                    heure_fin = line.heure_fin
                    nbre_repas = 0

                    heure_debut_str = self.float_to_hour_min_str(heure_debut)
                    heure_fin_str = self.float_to_hour_min_str(heure_fin)

                    if line.dejeuner == 'yes':
                        nbre_repas +=1
                    if line.diner == 'yes':
                        nbre_repas += 1
                    if self.is_heure_in_range(heure_retour, heure_debut, heure_fin):
                        if nbre_repas:
                            prix = 0
                            if 1 < jours_total <= 10:
                                prix = prix_unitaire
                            elif  11 <= jours_total <= 20:
                                prix = prix_unitaire * taux_75
                            elif 20 < jours_total:
                                prix = prix_unitaire * taux_50

                            montant = prix * nbre_repas
                            rec.lines_ids = [(0, 0, {
                                'name': f"{nbre_repas} repas : heure d'arrivée compris {heure_debut_str} <= {str(heure_retour)[:5]} <= {heure_fin_str}",
                                'prix_unitaire': prix,
                                'nbre': nbre_repas,
                                'montant': montant,
                                'indemnity_id': indemnity.id,
                            })]
                # === Palier dynamique pour jours intermédiaires ===
                if jours_inter > 0:
                    indemnity_id = self.env['interval.indemnity'].search([('emploi_category_id', '=', rec.emploi_category_id.id)])
                    if not indemnity_id:
                        raise UserError("Aucun intervalle d’indemnité trouvé.")
                    limit1 = indemnity_id.interval2
                    limit2 = indemnity_id.interval4
                    # + jour_parlier2
                    jour_parlier1 = 0
                    jour_parlier2 = 0
                    jour_parlier3 = 0
                    if 11 <= jours_total <= 20:
                        jour_parlier2 = 1
                        jour_parlier3 = 0
                        jour_parlier1 = 1
                    if 20 < jours_total:
                        jour_parlier2 = 0
                        jour_parlier3 = 1
                    palier_1 = min(jours_inter, limit1) - jour_parlier1
                    palier_2 = min(max(jours_inter - limit1, 0), limit2 - limit1) +jour_parlier2
                    palier_3 = max(jours_inter - limit2, 0) +jour_parlier3
                    if palier_1 and jours_total <= 10:
                        rec.lines_ids = [(0, 0, {
                            'name': f'Palier 1 : {palier_1} jours => {palier_1} * 2',
                            'prix_unitaire': prix_unitaire * taux_100,
                            'nbre': palier_1 * 2,
                            'montant': palier_1 * repas_par_jour * taux_100,
                            'indemnity_id': indemnity.id,
                        })]
                    if palier_2 and 11 <= jours_total <= 20:
                        prix = 0
                        if 1 < jours_total <= 10:
                            prix = prix_unitaire
                        elif 11 <= jours_total <= 20:
                            prix = prix_unitaire * taux_75
                        elif 20 < jours_total:
                            prix = prix_unitaire * taux_50
                        rec.lines_ids = [(0, 0, {
                            'name': f'Palier 2 : {palier_2} jours => {palier_2} * 2',
                            'prix_unitaire': prix,
                            'nbre': palier_2 * 2,
                            'montant': palier_2 * repas_par_jour * taux_75,
                            'indemnity_id': indemnity.id,
                        })]
                    if palier_3 and 20 < jours_total:
                        prix = 0
                        if 1 < jours_total <= 10:
                            prix = prix_unitaire
                        elif 11 <= jours_total <= 20:
                            prix = prix_unitaire * taux_75
                        elif 20 < jours_total:
                            prix = prix_unitaire * taux_50
                        rec.lines_ids = [(0, 0, {
                            'name': f'Palier 3 : {palier_3} jours => {palier_3} * 2',
                            'prix_unitaire': prix,
                            'nbre': palier_3 * 2,
                            'montant': palier_3 * repas_par_jour * taux_50,
                            'indemnity_id': indemnity.id,
                        })]
            if rec.type_destination == 'non_local':
                _logger.info(f'Type de destination : {rec.type_destination}')
                for line in forfais_repas_depart_ids:
                    # L'heure de interval de calcul des repas
                    heure_debut = line.heure_debut
                    heure_fin = line.heure_fin
                    heure_debut_str = self.float_to_hour_min_str(heure_debut)
                    heure_fin_str = self.float_to_hour_min_str(heure_fin)
                    # Initialisation du nombre de repas
                    nbre_repas = 0
                    if line.dejeuner == 'yes':
                        nbre_repas += 1
                    if line.diner == 'yes':
                        nbre_repas += 1
                    if self.is_heure_in_range(heure_depart, heure_debut, heure_fin):
                        montant = prix_unitaire * nbre_repas
                        if nbre_repas:
                            rec.lines_ids = [(0, 0, {
                                'name': f"{nbre_repas} repas : heure de départ compris {heure_debut_str} <= {str(heure_depart)[:5]} <= {heure_fin_str}",
                                'prix_unitaire': prix_unitaire,
                                'nbre': nbre_repas,
                                'montant': montant,
                                'indemnity_id': indemnity.id,
                            })]
                # === Repas jour d’arrivée ===
                forfais_repas_arrivee_ids = indemnity_id.mapped("forfais_repas_arrivee_ids")
                for line in forfais_repas_arrivee_ids:
                    # L'heure de interval de calcul des repas
                    heure_debut = line.heure_debut
                    heure_fin = line.heure_fin
                    heure_debut_str = self.float_to_hour_min_str(heure_debut)
                    heure_fin_str = self.float_to_hour_min_str(heure_fin)
                    # Initialisation du nombre de repas
                    nbre_repas = 0
                    if line.dejeuner == 'yes':
                        nbre_repas += 1
                    if line.diner == 'yes':
                        nbre_repas += 1
                    # Test si l'heure de retour est dans l'intervalle
                    if self.is_heure_in_range(heure_retour, heure_debut, heure_fin):
                        montant = prix_unitaire * nbre_repas
                        if nbre_repas:
                            rec.lines_ids = [(0, 0, {
                                'name': f"{nbre_repas} repas : heure de retour compris {heure_debut_str} <= {str(heure_retour)[:5]} <= {heure_fin_str}",
                                'prix_unitaire': prix_unitaire,
                                'nbre': nbre_repas,
                                'montant': montant,
                                'indemnity_id': indemnity.id,
                            })]
                # === Palier dynamique pour jours intermédiaires ===
                if jours_inter > 0:
                    indemnity_id = self.env['interval.indemnity'].search(
                        [('emploi_category_id', '=', rec.emploi_category_id.id)])
                    if not indemnity_id:
                        raise UserError("Aucun intervalle d’indemnité trouvé.")

                    # Calcul du reste de nombre de repas
                    rec.lines_ids = [(0, 0, {
                        'name': f"{jours_inter * 2} repas jours intermédiaires",
                        'prix_unitaire': prix_unitaire,
                        'nbre': jours_inter * 2,
                        'montant': repas_par_jour * jours_inter,
                        'indemnity_id': indemnity.id,
                    })]

    def float_to_hour_min_str(self, h_float):
        heures = int(h_float)
        minutes = int(round((h_float - heures) * 60))
        if minutes == 60:
            heures = (heures + 1) % 24
            minutes = 0
        return f"{heures:02d}:{minutes:02d}"

    def is_heure_in_range(self, heure, debut, fin):
        if debut <= fin:
            # intervalle normal, ex: 08:00 → 17:00
            return debut <= heure <= fin
        else:
            # intervalle nuit, ex: 19:00 → 06:59
            return heure >= debut or heure <= fin

    @api.depends('lines_ids.montant')
    def _get_montant(self):
        for rec in self:
            rec.montant = sum(line.montant for line in rec.lines_ids)

    @api.onchange('date_depart', 'date_retour')
    def _compute_nb_jours(self):
        for rec in self:
            if rec.date_retour and rec.date_depart:
                rec.nb_jours = (rec.date_retour - rec.date_depart).days + 1
            else:
                rec.nb_jours = 0

    def action_draft(self):
        for rec in self:
            self.env['hr.expense'].search([('indemnity_id', '=', rec.id)]).sudo().unlink()
            rec.state = 'draft'

    def action_done(self):
        for rec in self:
            sheet_ids = self.env['hr.expense.sheet'].search([('state', '!=', 'done'),('is_mission', '=', 'yes'),('beneficiaire_id', '=', rec.beneficiaire_id.id)])
            if sheet_ids:
                raise UserError(_("Vous avez des encours de mission pour ce bénéficiaire !"))
            rec.state = 'done'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def create_note_frais(self):
        product_id = self.env['product.product'].search([('default_code', '=', 'MISS')])
        data = {
            'name': self.name,
            'type_destination': self.type_destination,
            'total_amount_currency': self.montant,
            'payment_mode': 'company_account',
            'beneficiaire_id': self.beneficiaire_id.id,
            'employee_id': self.employee_id.id,
            'indemnity_id': self.id,
            'is_mission': 'yes',
            'product_id': product_id.id,
            'type_nv': 'remboursement_avance',
            'lines_ids': []
        }
        lines = []
        for line in self.lines_ids:
            data_dict = {
                'indemnity_id': line.indemnity_id.id,
                'name': line.name,
                'nbre': line.nbre,
                'prix_unitaire': line.prix_unitaire,
                'montant': line.montant,
                'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
            }
            lines.append(data_dict)
        if lines:
            data['lines_ids'] = [(0, 0, d) for d in lines]
        expense_id = self.env['hr.expense'].create(data)
        self.state = 'ndf'
        action = self.env["ir.actions.actions"]._for_xml_id("hr_expense.hr_expense_actions_my_all")
        action['res_id'] = expense_id.id
        action['views'] = [[self.env.ref('hr_expense.hr_expense_view_form').id, 'form']]
        return action

    def action_view_note_frais(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("hr_expense.hr_expense_actions_my_all")
        #action['views'] = [[self.env.ref('hr_expense.hr_expense_view_form').id, 'form']]
        action['domain'] = [('indemnity_id', 'in', self.ids)]
        return action


class HrExpenseIndemnityLine(models.Model):
    _name = 'hr.expense_indemnity.line'

    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    name = fields.Char("Désignation")
    prix_unitaire = fields.Float("Coût unitaire")
    nbre = fields.Float("Nbre", default=1)
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    montant = fields.Monetary("Sous total", currency_field='currency_id', compute='_get_montant', store=True, precompute=True)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity")

    @api.depends('prix_unitaire', 'nbre')
    def _get_montant(self):
        for rec in self:
            rec.montant = rec.nbre * rec.prix_unitaire


class CategoryIndemnity(models.Model):
    _name = 'category.indemnity'
    _rec_name = 'emploi_category_id'

    #name = fields.Char("Nom")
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


class HrContractCategory(models.Model):
    _name = 'hr.contract.category'
    _description = "Gestion des cetegories d'employee"
    _order = 'sequence'

    name = fields.Char('Désignation')
    code = fields.Char('Code')
    sequence = fields.Integer('Séquence')
    description = fields.Text('Description')


class IndemnityEmploiCategory(models.Model):
    _name = 'indemnity.emploi.category'

    name = fields.Char("Nom")


class HrExpense(models.Model):
    _inherit = "hr.expense"

    @api.model
    def _default_employee_id(self):
        employee = self.env.user.employee_id
        if not employee and not self.env.user.has_group('hr_expense.group_hr_expense_team_approver'):
            raise ValidationError(_('The current user has no related employee. Please, create one.'))
        return employee

    ref = fields.Char("Référence", default="Nouveau")
    indemnity_id = fields.Many2one("hr.expense.indemnity")
    journal_ndf_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Caisse")
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Initiateur",
        compute='_compute_employee_id', precompute=True, store=True, readonly=False,
        required=True,
        default=_default_employee_id,
        check_company=True,
        domain=[('filter_for_expense', '=', True)],
        tracking=True,
    )
    beneficiaire_id = fields.Many2one(comodel_name='hr.employee', string="Bénéficiaire")
    user_id = fields.Many2one(comodel_name='res.users',string="Manager", compute='_compute_from_beneficiaire_id',
                              store=True, readonly=True, tracking=True)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity", "Emploi")
    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement'),
        ('remboursement_avance', "Avance"),
    ], "Type note de frais", default="remboursement_no_avance")
    type_destination = fields.Selection([
        ('local', "Côte d'ivoire"),
        ('non_local', "Etranger"),
    ], "Type destination", default="local")
    lines_ids = fields.One2many("hr.expense.line", "hr_expense_id", "Ligne NDF")
    total_indemnite = fields.Monetary("Total indemnité", compute="_get_total_indemnite", store=True)
    state = fields.Selection(
        selection=[
            ('draft', 'To Report'),
            ('reported', 'To Submit'),
            ('submitted', 'Submitted'),
            ('approved', 'Contrôleur'),
            ('refused', 'Refused'),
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
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
        ],
        string="Status",
        #compute='_compute_state',
        #store=True,
        #readonly=True,
        #index=True,
        #copy=False,
        default='draft',
    )
    is_mission = fields.Selection([
        ('yes', 'Oui'),
        ('no', "Non"),
    ], "Est une mission", default="no")

    @api.onchange("type_nv")
    def _onchange_type_nv(self):
        if self.type_nv == 'remboursement_no_avance':
            self.payment_mode = 'own_account'
        else:
            self.payment_mode = 'company_account'

    @api.depends('sheet_id', 'sheet_id.account_move_ids', 'sheet_id.state')
    def _compute_state(self):
        for expense in self:
            if not expense.sheet_id:
                expense.state = 'draft'
            elif expense.sheet_id.state == 'draft':
                expense.state = 'reported'
            elif expense.sheet_id.state == 'cancel':
                expense.state = 'refused'
            #elif expense.sheet_id.state in {'approve', 'post'}:
            elif expense.sheet_id.state == 'approve':
                expense.state = 'approved'
            elif expense.sheet_id.state == 'submit':
                 expense.state = 'submitted'
            else:
                #expense.state = 'done'
                expense.state = expense.sheet_id.state

    @api.depends('beneficiaire_id')
    @api.onchange('beneficiaire_id')
    def _compute_from_beneficiaire_id(self):
        for sheet in self:
            sheet.user_id = sheet.beneficiaire_id.expense_manager_id or sheet.beneficiaire_id.parent_id.user_id

    @api.depends('lines_ids.montant')
    def _get_total_indemnite(self):
        for rec in self:
            rec.total_indemnite = sum(line.montant for line in rec.lines_ids)


    @api.depends("hr_expense_indemnity_id")
    @api.onchange("hr_expense_indemnity_id")
    def _get_lines_ids(self):
        for rec in self:
            if rec.hr_expense_indemnity_id:
                lines_ids = rec.hr_expense_indemnity_id.mapped("lines_ids")
                if lines_ids:
                    if not rec.lines_ids:
                        for line in lines_ids:
                            rec.lines_ids = [(0, 0, {
                                'indemnity_id': line.indemnity_id.id,
                                'montant': line.montant,
                                'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                            })]
                    else:
                        if len(rec.lines_ids) > 0:
                            for line in rec.lines_ids:
                                line.unlink()
                        for line in lines_ids:
                            rec.lines_ids = [(0, 0, {
                                'indemnity_id': line.indemnity_id.id,
                                'montant': line.montant,
                                'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                            })]

    def _get_default_expense_sheet_values(self):
        # If there is an expense with total_amount == 0, it means that expense has not been processed by OCR yet
        expenses_with_amount = self.filtered(lambda expense: not (
            expense.currency_id.is_zero(expense.total_amount_currency)
            or expense.company_currency_id.is_zero(expense.total_amount)
            or not float_round(expense.quantity, precision_rounding=expense.product_uom_id.rounding)
        ))

        if any(expense.state != 'draft' or expense.sheet_id for expense in expenses_with_amount):
            raise UserError(_("You cannot report twice the same line!"))
        if not expenses_with_amount:
            raise UserError(_("You cannot report the expenses without amount!"))
        if len(expenses_with_amount.mapped('employee_id')) != 1:
            raise UserError(_("You cannot report expenses for different employees in the same report."))
        if any(not expense.product_id for expense in expenses_with_amount):
            raise UserError(_("You can not create report without category."))
        if len(self.company_id) != 1:
            raise UserError(_("You cannot report expenses for different companies in the same report."))

        # Check if two reports should be created
        own_expenses = expenses_with_amount.filtered(lambda x: x.payment_mode == 'own_account')
        company_expenses = expenses_with_amount - own_expenses
        create_two_reports = own_expenses and company_expenses

        sheets = (own_expenses, company_expenses) if create_two_reports else (expenses_with_amount,)
        values = []
        for todo in sheets:
            if len(todo) == 1:
                expense_name = todo.name
            else:
                dates = todo.mapped('date')
                min_date = format_date(self.env, min(dates))
                max_date = format_date(self.env, max(dates))
                expense_name = min_date if max_date == min_date else f'{min_date} - {max_date}'

            values.append({
                'company_id': self.company_id.id,
                'employee_id': self[0].employee_id.id,
                'name': expense_name,
                'type_nv': self.type_nv,
                'ref': self.ref,
                'beneficiaire_id': self.beneficiaire_id.id,
                'is_mission': 'yes' if self.lines_ids else 'no',
                'user_id': self.user_id.id,
                'expense_line_ids': [Command.set(todo.ids)],
                'state': 'draft',
            })
        return values

    def action_submit_expenses(self):
        if self.filtered(lambda expense: not expense.is_editable):
            raise UserError(_('You are not authorized to edit this expense.'))
        sheets = self.env['hr.expense.sheet'].create(self._get_default_expense_sheet_values())
        self.create_indemnity_line(sheets)
        return {
            'name': _('New Expense Reports'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'context': self.env.context,
            'views': [[False, "list"], [False, "form"]] if len(sheets) > 1 else [[False, "form"]],
            'domain': [('id', 'in', sheets.ids)],
            'res_id': sheets.id if len(sheets) == 1 else False,
        }

    def create_indemnity_line(self, sheets):
        lines = []
        if self.lines_ids:
            for line in self.lines_ids:
                data_dict = {
                    'indemnity_id': line.indemnity_id.id,
                    'name': line.name,
                    'nbre': line.nbre,
                    'prix_unitaire': line.prix_unitaire,
                    'montant': line.montant,
                    'hr_expense_id': self.id,
                    'hr_expense_sheet_id': sheets.id,
                    'hr_expense_indemnity_id': line.hr_expense_indemnity_id.id,
                    #'payment_mode': 'own_account' if self.type_nv == 'remboursement_no_avance' else 'company_account',
                }
                lines.append(data_dict)
            if lines:
                for d in lines:
                    self.env['hr.expense_sheet.line'].create(d)

    def create(self, vals_list):
        if vals_list.get('ref', 'Nouveau') == 'Nouveau':
            vals_list['ref'] = self.env['ir.sequence'].next_by_code('hr.expense') or 'Nouveau'
        return super().create(vals_list)


class HrExpenseLine(models.Model):
    _name = "hr.expense.line"

    name = fields.Char("Désignation")
    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    montant = fields.Float("Montant", currency_field='currency_id')
    hr_expense_id = fields.Many2one("hr.expense")
    prix_unitaire = fields.Float("Coût unitaire")
    nbre = fields.Float("Nbre", default=1)
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity")


class AccountMove(models.Model):
    _inherit = "account.move"

    expense_sheet_id2 = fields.Many2one(comodel_name='hr.expense.sheet', ondelete='set null', copy=False, index='btree_not_null')

class AccountBankStatementLine(models.Model):

    _inherit = 'account.bank.statement.line'

    hr_expense_sheet_id = fields.Many2one("hr.expense.sheet")
    hr_expense_sheet_id2 = fields.Many2one("hr.expense.sheet")

class HrExpenseRefuseLine(models.Model):
    _name = "hr.expense.refuse.line"

    date = fields.Datetime("Date")
    user_id = fields.Many2one("res.users", "Utilisateur")
    reason = fields.Char(string='Raison')
    expense_sheet_id = fields.Many2one("hr.expense.sheet")


class HrExpenseSheetLine(models.Model):
    _name = "hr.expense_sheet.line"

    name = fields.Char("Désignation")
    indemnity_id = fields.Many2one("indemnity.indemnity", "Indemnité")
    hr_expense_id = fields.Many2one("hr.expense")
    hr_expense_sheet_id = fields.Many2one("hr.expense.sheet")
    prix_unitaire = fields.Float("Coût unitaire")
    nbre = fields.Float("Nbre", default=1)
    montant = fields.Float("Montant")
    montant_depense = fields.Float("Montant dépensé")
    currency_id = fields.Many2one('res.currency', store=True, tracking=True, string='Currency',
                                  default=lambda self: self.env.user.company_id.currency_id.id)
    hr_expense_indemnity_id = fields.Many2one("hr.expense.indemnity")


class HrExpenseSheet(models.Model):
    _inherit = "hr.expense.sheet"

    @api.model
    def _default_employee_id(self):
        return self.env.user.employee_id

    ref = fields.Char("Référence", default="Nouveau")
    journal_ndf_id = fields.Many2one("account.journal", domain=[('type', '=', 'cash')], string="Caisse")
    lines_ids = fields.One2many("hr.expense_sheet.line", "hr_expense_sheet_id", "Ligne NDF")
    historique_validation_ids = fields.One2many("historique.validation", "expense_sheet_id", "Ligne NDF")
    is_mission = fields.Selection([
        ('yes', 'Oui'),
        ('no', "Non"),
    ], "Est une mission", default="no")
    employee_id = fields.Many2one(
        comodel_name='hr.employee',
        string="Initiateur",
        required=True,
        readonly=True,
        default=_default_employee_id,
        domain=[('filter_for_expense', '=', True)],
        check_company=True,
        tracking=True,
    )
    beneficiaire_id = fields.Many2one(comodel_name='hr.employee', string="Bénéficiaire")
    user_id = fields.Many2one(
        comodel_name='res.users',
        string="Manager",
        #compute='_compute_from_employee_id', store=True, readonly=True,
        #domain=lambda self: [('groups_id', 'in', self.env.ref('hr_expense.group_hr_expense_team_approver').id)],
        #copy=False,
        tracking=True,
    )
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
        compute='_compute_state', store=True, readonly=True,
        index=True,
        required=True,
        default='draft',
        tracking=True,
        copy=False,
    )
    approval_state = fields.Selection(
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
            ('trop_percu', 'Trôp perçu => Avance à régulariser'),
            ('moins_percu', 'Moins perçu => Avance à régulariser'),
            ('treso_trop_percu', 'Trôp perçu Comptabilisé'),
            ('treso_moins_percu', 'Moins perçu Comptabilisé'),
            ('post', 'Comptabilisé'),
            ('done', 'Clotûré'),
            ('refused', 'Refusée'),
            ('cancel', 'Annulé')
        ],
        copy=False,
    )
    type_nv = fields.Selection([
        ('remboursement_no_avance', 'Remboursement'),
        ('remboursement_avance', "Avance"),
    ], "Type note de frais")
    remboursement = fields.Monetary("Montant réel depensé", currency_field='company_currency_id', tracking=True)
    is_remboursement_greater = fields.Boolean(default=False)
    diff_remboursement = fields.Monetary("Différence", currency_field='company_currency_id', store=True, compute="_get_diff_remboursement")
    attachment_ids = fields.Many2many('ir.attachment', 'hr_expense_sheet_attachment_rel',
                                       'hr_expense_sheet_id',
                                       'attachment_id', "Pièce justificatif")
    # account_move_ids2 = fields.One2many(
    #     string="Journal Entries",
    #     comodel_name='account.move', inverse_name='expense_sheet_id2', readonly=True,
    # )
    nb_account_move2 = fields.Integer(string="Number of Journal Entries", compute='_compute_nb_account_move2')
    email_to = fields.Char('Email', help="Email to")
    email_cc = fields.Char('Email', help="Email cc")
    url_link = fields.Char("Link", compute='get_url_direct_link')
    account_move_total = fields.Integer(string='Total', compute="_get_accout_move_count")
    account_move_total2 = fields.Integer(string='Total', compute="_get_accout_move_count")
    expense_refuse_ids = fields.One2many("hr.expense.refuse.line", "expense_sheet_id", "Ligne de refus")
    reason_refus = fields.Boolean()
    total_indemnite = fields.Monetary("Total indemnité", compute="_get_total_indemnite", store=True)
    #flow_id = fields.Many2one('workflow.model', string='Flow', compute='_get_workflow_validation')
    #check_validation = fields.Boolean("Etat de validation", default=False, compute="_check_validation")
    #final_state = fields.Boolean(string="État Final", default=False)

    # Moteur de Workfow
    # def _get_workflow_validation(self):
    #     wrkflw_obj = self.env['workflow.model']
    #     for res in self:
    #         workflow = wrkflw_obj.search([('model_name', '=', self._name), ('active', '=', True)])
    #         res.flow_id = workflow
    #
    # def _check_validation(self):
    #     for res in self:
    #         _logger.warning(res.state)
    #         res.check_validation = True
    #         transition = res.flow_id.get_transition(res.flow_id, res.state)
    #         if transition:
    #             # Vérifier les groupes de l'utilisateur
    #             user_groups_ids = self.env.user.groups_id.ids
    #             if transition.allowed_groups and not any(
    #                     group.id in user_groups_ids for group in transition.allowed_groups):
    #                 res.check_validation = False
    #
    # def submit_to_validate(self):
    #     for res in self:
    #         _logger.warning(res.state)
    #         transition = res.flow_id.get_transition(res.flow_id, res.state)
    #         if transition:
    #             res.state = transition.to_state.code
    #             res.final_state =  transition.to_state.is_final
    #             if transition.send_email:
    #                 for template in transition.mail_template_ids:
    #                     res._manage_notification(template)
    #         else:
    #             raise ValidationError("Aucune transition disponible")

    @api.depends('lines_ids.montant')
    def _get_total_indemnite(self):
        for rec in self:
            rec.total_indemnite = sum(line.montant for line in rec.lines_ids)
            if rec.is_mission == 'yes':
                rec.remboursement = sum(line.montant_depense for line in rec.lines_ids)

    @api.depends('employee_id', 'employee_id.department_id')
    def _compute_from_employee_id(self):
        for sheet in self:
            sheet.department_id = sheet.employee_id.department_id
            #sheet.user_id = sheet.employee_id.expense_manager_id or sheet.employee_id.parent_id.user_id

    def _get_accout_move_count(self):
        for rec in self:
            move_ids = self.env['account.bank.statement.line'].search([('hr_expense_sheet_id', '=', rec.id)])
            move_ids2 = self.env['account.bank.statement.line'].search([('hr_expense_sheet_id2', '=', rec.id)])
            rec.account_move_total = len(move_ids)
            rec.account_move_total2 = len(move_ids2)

    def send_notification(self, email_id, res_id, context=None):
        template_id = self.env['ir.model.data'].check_object_reference('note_frais_occs', email_id)
        try:
            mail_templ = self.env['mail.template'].browse(template_id[1])
            mail_templ.send_mail(res_id=res_id, force_send=True)
            return True
        except:
            return False

    @api.model
    def get_url_direct_link(self):
        base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
        action = self.env.ref('hr_expense.hr_expense_actions_my_all')
        menu = self.env.ref('hr_expense.menu_hr_expense_my_expenses_all')
        base_url += '/web#id=%d&view_type=form&model=%s' % (self.id, self._name)
        print(base_url)
        if base_url:
            # self.url_link = base_url
            self.write({'url_link': base_url})
            return base_url
        else:
            self.write({'url_link': '#'})
            return '#'

    # @api.depends('account_move_ids', 'payment_state', 'approval_state', 'remboursement')
    # def _compute_state(self):
    #     for sheet in self:
    #         #reasons = _("You cannot approve %s ")
    #         #raise UserError(reasons)
    #         if sheet.type_nv == 'remboursement_avance':
    #             if sheet.payment_state != 'not_paid' and not sheet.remboursement:
    #                 sheet.state = 'av_regul'
    #
    #             elif sheet.account_move_ids and not sheet.remboursement:
    #                 sheet.state = 'post'
    #             elif sheet.approval_state:
    #                 sheet.state = sheet.approval_state
    #             elif sheet.state == 'piece_trop_moins_percu':
    #                 if sheet.remboursement < sheet.total_amount:
    #                     sheet.state = 'treso_trop_percu'
    #                 if sheet.remboursement > sheet.total_amount:
    #                     sheet.state = 'treso_moins_percu'
    #             else:
    #                 sheet.state = 'draft'
    #         if sheet.type_nv == 'remboursement_no_avance':
    #             if sheet.payment_state != 'not_paid':
    #                 sheet.state = 'compta_no_avance_paiement'
    #             #if sheet.account_move_ids:
    #             #    sheet.state = 'post'
    #             elif sheet.approval_state:
    #                 sheet.state = sheet.approval_state
    #             else:
    #                 sheet.state = 'draft'

    def action_refus_sheet(self):
        self.get_url_direct_link()
        self.send_notification('email_action_refus_sheet', self.id, self.env.context)
        self.state = 'refused'
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'refused',
            'expense_sheet_id': self.id,
        })


    def _do_submit(self):
        self.write({'approval_state': 'submit'})
        #self.sudo().activity_update()

    def test(self):
        #self.write({'approval_state': 'compta_no_avance_paiement'})
        #self.write({'state': 'compta'})
        self.write({'state': 'is_remboursement_small'})

    """ 
    Initiateur : Soumettre au senior manager
    """
    def action_submit_sheet(self):
        #self._do_submit()
        notif = []
        group_id = self.env.ref('note_frais_occs.group_senior_manager').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_submit_sheet', self.id, self.env.context)
        self.write({'state': 'submit'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'submit',
            'expense_sheet_id': self.id,
        })

    """
    Senior manager : Approuver "Soumettre au contrôleur"
    """
    def action_approve_expense_sheets(self):
        self._check_can_approve()
        self._validate_analytic_distribution()
        duplicates = self.expense_line_ids.duplicate_expense_ids.filtered(lambda exp: exp.state in {'approved', 'done'})
        if duplicates:
            action = self.env["ir.actions.act_window"]._for_xml_id('hr_expense.hr_expense_approve_duplicate_action')
            action['context'] = {'default_sheet_ids': self.ids, 'default_expense_ids': duplicates.ids}
            return action
        notif = []
        group_id = self.env.ref('note_frais_occs.group_controleur_gestion').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_approve_expense_sheets', self.id, self.env.context)
        #self._do_approve()
        self.state = 'approve'
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'approve',
            'expense_sheet_id': self.id,
        })

    def _do_approve(self):
        for sheet in self.filtered(lambda s: s.state in {'submit', 'draft'}):
            sheet.write({
                'approval_state': 'approve',
                'user_id': sheet.user_id.id or self.env.user.id,
                'approval_date': fields.Date.context_today(sheet),
            })
        #self.activity_update()

    def _do_reset_approval(self):
        self.sudo().write({'approval_state': False})
        #self.activity_update()

    def _do_refuse(self, reason):
        self.write({'state': 'cancel'})
        subtype_id = self.env['ir.model.data']._xmlid_to_res_id('mail.mt_comment')
        for sheet in self:
            sheet.message_post_with_source(
                'hr_expense.hr_expense_template_refuse_reason',
                subtype_id=subtype_id,
                render_values={'reason': reason, 'name': sheet.name},
            )
        #self.activity_update()

    # Contrôleur de gestion ⇒ Directeur des opérations
    def action_controleur_approve_sheets(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_directeur_operations').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_controleur_approve_sheets', self.id, self.env.context)
        self.write({'state': 'd_opp'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'd_opp',
            'expense_sheet_id': self.id,
        })

    # Directeur des opérations ⇒ Trésorier ou Comptable
    def action_dopp_approve_sheets(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_comptable').id if self.remboursement else self.env.ref('note_frais_occs.group_tresorier').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
        if self.type_nv == 'remboursement_avance':
            if self.remboursement:
                self.write({'state': 'compta'})
                self.get_url_direct_link()
                self.send_notification('email_action_dopp_approve_sheets_comptable', self.id, self.env.context)
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'compta',
                    'expense_sheet_id': self.id,
                })
            else:
                self.write({'state': 'treso'})
                self.get_url_direct_link()
                self.send_notification('email_action_dopp_approve_sheets_treso', self.id, self.env.context)
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'treso',
                    'expense_sheet_id': self.id,
                })
        if self.type_nv == 'remboursement_no_avance':
            self.write({'state': 'compta_no_avance'})
            self.get_url_direct_link()
            self.send_notification('email_action_dopp_approve_sheets_comptable', self.id, self.env.context)
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'compta_no_avance',
                'expense_sheet_id': self.id,
            })

    # Comptable ⇒ Soumettre à la trésorie pour décaissement
    def action_compta_to_treso(self):
        notif = []
        group_id = self.env.ref('note_frais_occs.group_tresorier').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
        self.write({'state': 'treso_no_avance'})
        self.get_url_direct_link()
        self.send_notification('email_action_compta_to_treso', self.id, self.env.context)
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'treso_no_avance',
            'expense_sheet_id': self.id,
        })

    # Soumettre à l'assistante pour clôture
    def action_done(self):
        #self._check_info_remboursement()
        self.write({'state': 'done'})
        self.get_url_direct_link()
        self.send_notification('email_action_treso_decaissement_ok', self.id, self.env.context)
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'done',
            'expense_sheet_id': self.id,
        })

    # Assistante ⇒ soumission pour validation : Si Remboursement < Avance
    def action_assistante_to_compta(self):
        for rec in self:
            rec._check_info_remboursement()
            if rec.state == 'is_remboursement_small':
                notif = []
                group_id = self.env.ref('note_frais_occs.group_comptable').id
                if group_id:
                    group = self.env['res.groups'].browse(group_id)
                    if group:
                        if group.users:
                            for user in group.users:
                                if user.email:
                                    notif.append(user.email)
                if notif:
                    joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                    self.write({'email_to': joined_emails})
                self.get_url_direct_link()
                self.send_notification('email_action_assistante_sheet_trop_percu', self.id, self.env.context)
                rec.state = 'trop_percu'
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'trop_percu',
                    'expense_sheet_id': self.id,
                })
            if rec.state == 'is_remboursement_greater':
                notif = []
                group_id = self.env.ref('note_frais_occs.group_comptable').id
                if group_id:
                    group = self.env['res.groups'].browse(group_id)
                    if group:
                        if group.users:
                            for user in group.users:
                                if user.email:
                                    notif.append(user.email)
                if notif:
                    joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                    self.write({'email_to': joined_emails})
                self.get_url_direct_link()
                self.send_notification('email_action_assistante_sheet_moins_percu', self.id, self.env.context)
                rec.state = 'moins_percu'
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'moins_percu',
                    'expense_sheet_id': self.id,
                })

    def account_move_list(self):
        self.ensure_one()
        return self.env['account.bank.statement.line']._action_open_bank_reconciliation_widget(
            extra_domain=[('hr_expense_sheet_id', '=', self.id)],
            default_context={
                'search_default_journal_id': self.journal_ndf_id.id,
                'default_journal_id': self.journal_ndf_id.id
            },
        )

    def account_move_list2(self):
        self.ensure_one()
        return self.env['account.bank.statement.line']._action_open_bank_reconciliation_widget(
            extra_domain=[('hr_expense_sheet_id2', '=', self.id)],
            default_context={
                'search_default_journal_id': self.journal_ndf_id.id,
                'default_journal_id': self.journal_ndf_id.id
            },
        )

    # Comptable ⇒ enregistrement paiement trop perçu
    def action_register_trop_percu(self):
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Trop perçu {rec.employee_id.name}: {expense_name}'
            diff = rec.total_amount - rec.remboursement
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': diff,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id': rec.id
            }
            # Création de la pièce du trop perçu
            rec.env['account.bank.statement.line'].create(data)

            notif = []
            group_id = rec.env.ref('note_frais_occs.group_tresorier').id
            if group_id:
                group = rec.env['res.groups'].browse(group_id)
                if group:
                    if group.users:
                        for user in group.users:
                            if user.email:
                                notif.append(user.email)
            if notif:
                joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                rec.write({'email_to': joined_emails})
            rec.get_url_direct_link()
            rec.send_notification('email_action_notifier_tresorier_trop_percu', rec.id, rec.env.context)
            rec.write({'state': 'treso_trop_percu'})
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'treso_trop_percu',
                'expense_sheet_id': self.id,
            })

    # Comptable ⇒ enregistrement paiement moins perçu
    def action_register_moins_percu(self):
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal de caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Moins perçu {rec.employee_id.name}: {expense_name}'
            diff = rec.remboursement - rec.total_amount
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': diff,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id': rec.id
            }
            # Création de la pièce du moins perçu
            rec.env['account.bank.statement.line'].create(data)
            notif = []
            group_id = rec.env.ref('note_frais_occs.group_tresorier').id
            if group_id:
                group = rec.env['res.groups'].browse(group_id)
                if group:
                    if group.users:
                        for user in group.users:
                            if user.email:
                                notif.append(user.email)
            if notif:
                joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
                rec.write({'email_to': joined_emails})
            rec.get_url_direct_link()
            rec.send_notification('email_action_notifier_tresorier_moins_percu', rec.id, rec.env.context)
            rec.write({'state': 'treso_moins_percu'})
            self.env['historique.validation'].create({
                'date_validation': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'state': 'treso_moins_percu',
                'expense_sheet_id': self.id,
            })

    # Assistante ⇒ soumission pour validation : Si Remboursement > Avance
    def action_assistante_senior_manager(self):
        self._check_info_remboursement()
        notif = []
        group_id = self.env.ref('note_frais_occs.group_senior_manager').id
        if group_id:
            group = self.env['res.groups'].browse(group_id)
            if group:
                if group.users:
                    for user in group.users:
                        if user.email:
                            notif.append(user.email)
        if notif:
            joined_emails = ','.join(notif) if len(notif) > 1 else notif[0]
            self.write({'email_to': joined_emails})
            self.get_url_direct_link()
            self.send_notification('email_action_submit_sheet', self.id, self.env.context)
        self.write({'state': 'submit'})
        self.env['historique.validation'].create({
            'date_validation': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'state': 'submit',
            'expense_sheet_id': self.id,
        })


    @api.depends("remboursement")
    @api.onchange("remboursement")
    def _get_diff_remboursement(self):
        for rec in self:
            if rec.remboursement:
                if rec.remboursement > rec.total_amount:
                    rec.is_remboursement_greater = True
                    self.write({'state': 'is_remboursement_greater'})
                    rec.state = 'is_remboursement_greater'
                if rec.remboursement < rec.total_amount:
                    rec.state = 'is_remboursement_small'
                rec.diff_remboursement = rec.total_amount - rec.remboursement
                if rec.remboursement == rec.total_amount:
                    self.write({'state': 'is_remboursement_equal'})
            else:
                rec.diff_remboursement = 0
                rec.is_remboursement_greater = False

    def _check_can_create_move(self):
        """if any(sheet.state != 'approve' for sheet in self):
            raise UserError(_("You can only generate accounting entry for approved expense(s)."))"""

        if any(not sheet.journal_id for sheet in self):
            raise UserError(_("Specify expense journal to generate accounting entries."))

        missing_email_employees = self.filtered(lambda sheet: not sheet.employee_id.work_email).employee_id
        if missing_email_employees:
            action = self.env['ir.actions.actions']._for_xml_id('hr.open_view_employee_tree')
            action['domain'] = [('id', 'in', missing_email_employees.ids)]
            raise RedirectWarning(_("The work email of some employees is missing. Please add it on the employee form"),
                                  action, _("Show missing work email employees"))


    def _check_info_remboursement(self):
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            #('type', '=', 'binary')
        ])
        if not attachments:
            raise ValidationError(_("Veuillez joindre une pièce justificative !"))

    def action_move_create(self):
        #self._check_info_remboursement()
        #raise ValidationError(_("Veuillez joindre une pièce justificative !"))
        #self._check_can_create_move()
        #self._do_create_moves()
        for rec in self:
            if not rec.journal_ndf_id:
                raise UserError(_("Merci de sélectionner un journal caisse"))
            expense_name = rec.name.split('\n')[0][:64]
            name = f'Sortie de caisse {rec.employee_id.name}: {expense_name}'
            data = {
                'date': fields.Date.context_today(self),
                'payment_ref': name,
                'amount': - rec.total_amount,
                'journal_id': rec.company_id.journal_id.id if rec.company_id.journal_id else rec.journal_ndf_id.id,
                'hr_expense_sheet_id2': rec.id
            }
            # Création de la pièce du moins perçu
            rec.env['account.bank.statement.line'].create(data)
            if rec.type_nv == 'remboursement_avance':
                if not rec.remboursement:
                    rec.state = 'av_regul'
                    self.env['historique.validation'].create({
                        'date_validation': fields.Datetime.now(),
                        'user_id': self.env.user.id,
                        'state': 'av_regul',
                        'expense_sheet_id': self.id,
                    })
            else:
                rec.write({'state': 'compta_no_avance_paiement'})
                self.env['historique.validation'].create({
                    'date_validation': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'state': 'compta_no_avance_paiement',
                    'expense_sheet_id': self.id,
                })

    def create_piece(self, diff, move_type, journal_id, account_id, name):
        mv_list = []
        for line in self.expense_line_ids:
            ml_data = {
                'name': name,
                'account_id': account_id,
                'quantity': 1,
                'price_unit': diff,
                'product_id': line.product_id.id,
                'product_uom_id': line.product_uom_id.id,
                #'analytic_distribution': self.expense_line_ids.mapped('analytic_distribution'),
                'expense_id': line.id,
                'partner_id': self.employee_id.sudo().work_contact_id.id,
                'tax_ids': [],
            }
            mv_list.append(ml_data)

        data = {
            'name': '/',
            'date': self.accounting_date or max(self.expense_line_ids.mapped('date')) or fields.Date.context_today(self),
            'expense_sheet_id2': self.id,
            'invoice_date': self.accounting_date or fields.Date.context_today(self),
            'journal_id': journal_id,
            'ref': f'Trop perçu {self.name} {self.employee_id.name}',
            'move_type': move_type,
            'partner_id': self.employee_id.sudo().work_contact_id.id,
            'currency_id': self.currency_id.id,
            'invoice_line_ids': [Command.create(data) for data in mv_list],
        }
        move = self.env['account.move'].sudo().create(data)
        #move.action_post()
        return move

    @api.model_create_multi
    def create(self, vals_list):
        context = clean_context(self.env.context)
        context.update({
            'mail_create_nosubscribe': True,
            'mail_auto_subscribe_no_notify': True,
        })
        sheets = super(HrExpenseSheet, self.with_context(context)).create(vals_list)
        #sheets.activity_update()
        return sheets


    def activity_update(self):
        reports_requiring_feedback = self.env['hr.expense.sheet']
        reports_activity_unlink = self.env['hr.expense.sheet']
        for expense_report in self:
            if expense_report.state == 'submit':
                expense_report.activity_schedule(
                    'hr_expense.mail_act_expense_approval',
                    user_id=expense_report.sudo()._get_responsible_for_approval().id or self.env.user.id)
            elif expense_report.state == 'approve':
                reports_requiring_feedback |= expense_report
            elif expense_report.state in {'draft', 'cancel'}:
                print('here !!')
                reports_activity_unlink |= expense_report
        if reports_requiring_feedback:
            reports_requiring_feedback.activity_feedback(['hr_expense.mail_act_expense_approval'])
        if reports_activity_unlink:
            reports_activity_unlink.activity_unlink(['hr_expense.mail_act_expense_approval'])
