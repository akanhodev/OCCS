from datetime import date

from odoo import models, fields, _
from odoo.exceptions import ValidationError
import logging
_logger = logging.getLogger(__name__)


class SuiviProjetWizard(models.Model):
    _name = "suivi.projet.wizard"
    _description = "Vue Suivi Projets"

    date_debut = fields.Date(string="Date de début", default=lambda self: date.today().replace(day=1))
    date_fin = fields.Date(string="Date de fin", default=fields.Date.context_today)

    # appro_id = fields.Many2many("appro.caisse.chantier", string="Appro caisse")
    # decaissement_id = fields.Many2many("decaissement.chantier", string="Decaissement")

    def action_show_report(self):
        self.env['suivi.projet.line'].search([]).unlink()
        controle_data = self.action_print_report()
        print(controle_data)
        _logger.warning("Attention, test warning ! %s", controle_data)
        if not controle_data:
            raise ValidationError(_("Aucun enregistrement trouvé pour la période !"))
        for data in controle_data:
            self.env['suivi.projet.line'].create(data)
            # Retourner une vue liste sur les résultats
        return {
            'type': 'ir.actions.act_window',
            'name': 'Résultats suivi projet',
            'res_model': 'suivi.projet.line',
            'view_mode': 'tree',
            'target': 'current',
        }

    def action_print_report(self):
        domain = [('date_recept', '>=', self.date_debut), ('date_recept', '<=', self.date_fin)]
        data_list = []
        project_ids = self.env['project.project'].search(domain)
        for project in project_ids:
            purchase_ids = self.env['purchase.order'].search([('project_id', '>=', project.id)])
            prestataires = ', '.join(purchase_ids.mapped('partner_id.name')) if purchase_ids else ' '
            data = {
                "reference": project.reference, # Ref
                "date_recep": project.date_recept if project.date_recept else None, # Date Réception
                "fin_prev": project.date,  # Date de fin prévue
                "statut": project.stage_id.name if project.stage_id else '', # Statut
                "partner_id": project.partner_id.name if project.partner_id else '', # Client
                "domaine": project.domaine_id.name if project.domaine_id else '', # Type
                "chef_projet": project.user_id.name if project.user_id else '', # Chef de projet
                "commercial": project.saler_user_id.name if project.saler_user_id else '', # Commercial
                "ca_sale": project.ca_sale if project.ca_sale else 0.0, # CA HT
                "service_charge": project.service_charge if project.service_charge else 0.0, # Charge HT
                "sale_margin": project.sale_margin if project.sale_margin else 0.0, # EBITDA
                "taux_avancement": 0.0, # Taux d’avancement
                "date_pv": project.date_pv if project.date_pv else None, # Date PV
                "name": project.name, # Intitulé du projet
                "projet_risque": project.projet_risque, # Projet à risque
                "secteur": project.segmentation_id.name if project.segmentation_id else ' ', #company_type
                "prestataires": prestataires, # Nom des prestataires
                "contrat_maintenance": " ",# Présence contrat de maintenance
                "renouvellement": " ", # Périodicité Renouvellement
                "date_debut_contrat_maintenance": None, # Date début contrat maintenance
                "date_fin_contrat_maintenance": None, # Date fin contrat maintenance
                "licence": " ", # Présence d'une licence
                "renouvellement_licence": " ", # Renouvellement licence
                "date_debut_contrat_licence": None, # Date début contrat licence
                "date_fin_contrat_licence": None, # Date fin contrat licence
            }
            data_list.append(data)
        return data_list

    def _print_report(self, data):
        return self.env["ir.actions.report"].search([("report_name", "=", 'project_occs.suivi_projet_xlsx')],
                                                    limit=1, ).report_action(self, data=data)

    def print_report(self):
        self.ensure_one()
        suivi_projet_data = self.action_print_report()
        print(suivi_projet_data)
        _logger.warning("Attention, test warning ! %s", suivi_projet_data)
        #raise ValidationError(_("Aucun enregistrement trouvé pour la période ! %s") % suivi_projet_data)
        if suivi_projet_data:
            data = {
                'ids': self.id,
                'model': 'suivi.projet.wizard',
                'suivi_projet_data': suivi_projet_data,
            }
            return self._print_report(data)
        else:
            raise ValidationError(_("Aucun enregistrement trouvé pour la période !"))


class SuiviProjetLine(models.TransientModel):
    _name = 'suivi.projet.line'
    _description = "suivi projet line"
    _transient_max_hours = 1

    reference = fields.Char("Ref")
    date_recep = fields.Date("Date Réception")
    fin_prev = fields.Date("Date de fin prévue")  # Non OK (si non calculé ou pas dispo en base)
    statut = fields.Char("Statut")
    taux_avancement = fields.Float("Taux d’avancement")
    date_pv = fields.Date("Date PV")
    partner_id = fields.Char("Client")
    name = fields.Char("Intitulé du projet")
    projet_risque = fields.Char("Projet à risque")  # Non OK
    domaine = fields.Char("Type")
    secteur = fields.Char("Secteur")  # Non OK
    chef_projet = fields.Char("Chef de projet")
    commercial = fields.Char("Commercial")
    ca_sale = fields.Float("CA HT")
    prestataires = fields.Char("Nom des prestataires")  # Non OK
    service_charge = fields.Float("Charge HT")
    contrat_maintenance = fields.Char("Présence contrat de maintenance")  # Non OK
    renouvellement = fields.Char("Périodicité de renouvellement")  # Non OK
    date_debut_contrat_maintenance = fields.Date("Date début contrat maintenance")  # Non OK
    date_fin_contrat_maintenance = fields.Date("Date fin contrat maintenance")  # Non OK
    licence = fields.Char("Présence d'une licence")  # Non OK
    renouvellement_licence = fields.Char("Renouvellement licence")  # Non OK
    date_debut_contrat_licence = fields.Date("Date début contrat licence")  # Non OK
    date_fin_contrat_licence = fields.Date("Date fin contrat licence")  # Non OK
    sale_margin = fields.Float(string="EBITDA")




