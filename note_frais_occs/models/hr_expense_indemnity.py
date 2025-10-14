# -*- coding: utf-8 -*-
from datetime import timedelta, time
import logging

from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)
from odoo import fields, models, api, _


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
        ir_attachment = self.env['ir.attachment']
        attachments = ir_attachment.sudo().search([('res_model', '=', self._name), ('res_id', '=', expense_id.id)])
        if attachments:
            for attachment in attachments:
                ir_attachment.sudo().create({
                    'name': attachment.name,
                    'type': attachment.type,
                    'datas': attachment.datas,
                    'res_model': expense_id._name,
                    'res_id': expense_id.id,
                    'mimetype': attachment.mimetype,
                    'description': attachment.description,
                })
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
