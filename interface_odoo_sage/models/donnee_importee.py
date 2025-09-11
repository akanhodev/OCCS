from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime

from itertools import groupby
from operator import itemgetter

import base64

import logging

_logger = logging.getLogger(__name__)

class LotImport(models.Model):
    _name = 'lot.import'
    _description = 'Lot d\'import'
    _order = 'date_import desc'

    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: self.env['ir.sequence'].next_by_code('lot.import.seq')
    )
    fichier = fields.Binary("Fichier PNM", required=True)
    date_import = fields.Datetime(
        string='Date d\'import',
        required=True,
        default=fields.Datetime.now,
        readonly=True
    )
    description = fields.Text(
        string='Description',
        help='Description détaillée du lot d\'import'
    )
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('en_cours', 'En cours'),
        ('valide', 'Validé'),
        ('comptabilise', 'Comptabilisé'),
        ('annule', 'Annulé')
    ], string='État', default='draft', required=True)
    donnee_ids = fields.One2many(
        'donnee.importee',
        'lot_id',
        string='Données importées'
    )
    nombre_lignes = fields.Integer(
        string='Nombre de lignes',
        compute='_compute_nombre_lignes',
        store=True
    )
    user_id = fields.Many2one(
        'res.users',
        string='Importé par',
        default=lambda self: self.env.user,
        readonly=True
    )
    journal_id = fields.Many2one("account.journal", "Journal", required=True)
    # Ajouter dans la classe LotImport
    pieces_ids = fields.Many2many(
        'account.move',
        string='Pièces comptables générées',
        readonly=True,
    )

    def importer_fichier(self):
        #if not self.nom_fichier or not self.nom_fichier.lower().endswith(".pnm"):
        #    raise ValidationError(_("Seuls les fichiers avec l'extension '.pnm' sont autorisés."))

        contenu = base64.b64decode(self.fichier).decode("utf-8").splitlines()
        configurations = self.env["pnm.configuration"].search([])

        self.donnee_ids.unlink()

        for ligne in contenu:
            ligne = ligne.rstrip()
            if not ligne or ligne.startswith("OMCI") or len(ligne) < 90:
                continue

            valeurs = {
                'lot_id': self.id,
            }
            for config in configurations:
                extrait = ligne[config.position_start:config.position_end].strip()
                if config.is_montant:
                    try:
                        extrait = int(extrait.rstrip("N").replace(" ", ""))
                    except Exception:
                        extrait = 0
                if config.is_date:
                    try:
                        date_str = str(extrait)
                        # Format: JJMMAA
                        date = datetime.strptime(date_str, "%d%m%y")

                        extrait = date.strftime("%Y-%m-%d")
                    except Exception:
                        extrait = 0
                valeurs[config.name] = extrait

            self.env["donnee.importee"].create(valeurs)

    def _get_analytic_account(self, centre_cout):
        """
        Fonction utilitaire pour trouver le compte analytique
        correspondant au centre de coût.
        Si le compte analytique n'existe pas, il est automatiquement créé.
        """
        if not centre_cout:
            return False

        AnalyticAccount = self.env['account.analytic.account']

        # Recherche du compte analytique existant
        analytic = AnalyticAccount.search([
            ('code', '=', centre_cout),
            ('company_id', '=', self.env.company.id)
        ], limit=1)

        # Si le compte n'existe pas, on le crée
        if not analytic:
            analytic_vals = {
                'name': f"Centre de coût {centre_cout}",
                'code': centre_cout,
                'company_id': self.env.company.id,
                'plan_id': self.env['account.analytic.plan'].search([], limit=1, order='sequence desc').id or False,
            }
            analytic = AnalyticAccount.create(analytic_vals)
            # Journaliser la création
            _logger.info(f"Création automatique du compte analytique pour le centre de coût {centre_cout}")

        return analytic.id

    def generer_pieces_comptables(self):
        """
        Génère les pièces comptables (account.move) à partir des données importées
        Cette fonction crée une écriture comptable pour chaque donnée importée
        du lot
        """
        self.ensure_one()
        if self.state != 'valide':
            raise UserError(_("Vous ne pouvez générer des pièces comptables que pour un lot validé."))

        AccountMove = self.env['account.move']
        AccountMoveLine = self.env['account.move.line']

        # Regrouper les données par date pour créer une pièce par date
        donnees_par_date = {}
        for donnee in self.donnee_ids.filtered(lambda l: l.centre_cout):
            if not donnee.date in donnees_par_date:
                donnees_par_date[donnee.date] = []
            donnees_par_date[donnee.date].append(donnee)

        pieces_created = []
        for date, donnees in donnees_par_date.items():
            # Création de la pièce comptable
            move_vals = {
                'journal_id': self.journal_id.id,
                'date': date,
                'ref': f"Import {self.name}",
                'move_type': 'entry',
            }
            move = AccountMove.create(move_vals)
            _logger.warning(move)
            lines_ids = []
            pieces_created.append(move.id)

            # Création des lignes d'écriture
            for donnee in donnees:
                if not donnee.account_code:
                    continue

                account = self.env['account.account'].search([
                    ('code', '=', donnee.account_code),
                    ('company_id', '=', self.env.company.id)
                ], limit=1)

                if not account:
                    account = self.env['account.account'].create({
                        'code': donnee.account_code,
                        'company_id':self.env.company.id,
                        'name': donnee.account_code,
                    })

                debit = donnee.montant if donnee.sens.upper() == 'D' else 0
                credit = donnee.montant if donnee.sens.upper() == 'C' else 0

                line_vals = {
                    'move_id': move.id,
                    'name': donnee.libelle or donnee.operation,
                    'account_id': account.id,
                    'debit': debit,
                    'credit': credit,
                    'analytic_distribution': {str(self._get_analytic_account(donnee.centre_cout)): 100},
                    'date': date,
                }
                lines_ids.append(line_vals)
            _logger.warning(lines_ids)
            AccountMoveLine.create(lines_ids)
            # Vérifier l'équilibrage de la pièce


        return {
            'type': 'ir.actions.act_window',
            'name': _('Pièces comptables générées'),
            'res_model': 'account.move',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', pieces_created)],
        }

    @api.depends('donnee_ids')
    def _compute_nombre_lignes(self):
        for lot in self:
            lot.nombre_lignes = len(lot.donnee_ids)

    def action_valider(self):
        self.write({'state': 'valide'})

    def action_annuler(self):
        self.write({'state': 'annule'})

    def action_remettre_en_cours(self):
        self.write({'state': 'en_cours'})

    def action_remettre_brouillon(self):
        self.write({'state': 'draft'})

    def action_compute_subline(self):
        # Regrouper
        for master, lines in groupby(self.donnee_ids, key=itemgetter('libelle')):
            _logger.warning(master)
            lines = list(lines)
            total = cumul = 0
            if lines:
                for line in lines:
                    if line.centre_cout:
                        cumul += line.montant
                    if not line.centre_cout:
                        total = line.montant
            _logger.warning(f"Total: {total}, Cumul: {cumul}")


class DonneeImportee(models.Model):
    _name = "donnee.importee"
    _description = "Donnée importée depuis fichier PNM"

    operation = fields.Char("Opération")
    centre_cout = fields.Char("Centre de coût")
    account_code = fields.Char("compte comptable")
    libelle = fields.Char("Libellé")
    sens = fields.Char("Sens")
    montant = fields.Float("Montant")
    lot_id = fields.Many2one(
        'lot.import',
        string='Lot d\'import',
        required=False,
        ondelete='cascade'
    )
    journal_id = fields.Many2one("account.journal", "Journal", related='lot_id.journal_id')
    date = fields.Date("Date")
    date_creation = fields.Datetime(
        string='Date de création',
        default=fields.Datetime.now,
        readonly=True
    )
    state = fields.Selection(
        related='lot_id.state',
        string='État',
        store=True
    )


class DonneeImporteeDetail(models.Model):
    _name = "donnee.importee.detail"
    _description = "Donnée détails"

    name = fields.Char("Opération")
    account_code = fields.Char("compte comptable")
    libelle = fields.Char("Libellé")
    amount_total = fields.Float("Montant Total")
    amount_cumul_lines = fields.Float("Montant lignes cumul")
    lot_id = fields.Many2one("lot.import")
    number_lines = fields.Integer("Nombre de lignes")
