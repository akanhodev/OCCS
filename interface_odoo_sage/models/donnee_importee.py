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
    date_comptabilisation = fields.Datetime(
        string='Date de comptabilisation',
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
    company_id = fields.Many2one("res.company","Société", default=lambda self: self.env.company)
    # Ajouter dans la classe LotImport
    pieces_ids = fields.Many2many(
        'account.move',
        string='Pièces comptables générées',
        readonly=True,
    )
    total_debit = fields.Float("Total debit", digits=(16, 0), compute="_get_total_amount", store=True)
    total_credit = fields.Float("Total credit", digits=(16, 0), compute="_get_total_amount", store=True)
    balance = fields.Float("Balance", digits=(16, 0), compute="_get_total_amount", store=True)
    detail_ids = fields.One2many("donnee.importee.detail", "lot_id" , string="Details de l'import")
    pieces_count = fields.Integer("Nombre de pièces", compute="_compute_pieces_count")

    def _compute_pieces_count(self):
        for lot in self:
            lot.pieces_count = len(lot.pieces_ids)

    def action_view_move(self, moves=False):
        if not moves:
            moves = self.mapped('pieces_ids')
        action = self.env['ir.actions.actions']._for_xml_id('account.action_move_out_invoice_type')
        if len(moves) > 1:
            action['domain'] = [('id', 'in', moves.ids)]
        elif len(moves) == 1:
            form_view = [(self.env.ref('account.view_move_form').id, 'form')]
            if 'views' in action:
                action['views'] = form_view + [(state,view) for state,view in action['views'] if view != 'form']
            else:
                action['views'] = form_view
            action['res_id'] = moves.id
        else:
            action = {'type': 'ir.actions.act_window_close'}
        return action

    @api.onchange('pieces_ids')
    @api.depends('pieces_ids')
    def _get_total_amount(self):
        for lot in self:
            total_debit = total_credit = balance = 0
            for piece in lot.pieces_ids:
                total_debit += sum(line.debit for line in piece.line_ids)
                total_credit += sum(line.credit for line in piece.line_ids)
            balance = total_credit - total_credit
            lot.total_debit = total_debit
            lot.total_credit = total_credit
            lot.balance = balance

    @api.onchange('journal_id', 'fichier')
    def onChangeFichier(self):
        self.ensure_one()
        if self.fichier :
            self.pieces_ids = False
            self.nombre_lignes = 0
            self.total_debit = 0
            self.total_credit = 0
            self.balance = 0
            self.donnee_ids.unlink()

    def importer_fichier(self):
        #if not self.nom_fichier or not self.nom_fichier.lower().endswith(".pnm"):
        #    raise ValidationError(_("Seuls les fichiers avec l'extension '.pnm' sont autorisés."))

        contenu = base64.b64decode(self.fichier).decode("utf-8").splitlines()
        configurations = self.env["pnm.configuration"].search([])

        self.donnee_ids.unlink()

        _logger.warning("Nous sommes dedans de importer_fichier")

        for ligne in contenu:
            ligne = ligne.rstrip()
            _logger.warning(ligne)
            if not ligne or len(ligne) < 90:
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

    def generer_pieces_comptables(self):
        """
        Génère les pièces comptables (account.move) à partir des données importées
        Cette fonction crée une écriture comptable pour chaque donnée importée
        du lot, avec regroupement par date et code comptable, et contrôle des centres de coût
        """
        self.ensure_one()
        if self.state != 'valide':
            raise UserError(_("Vous ne pouvez générer des pièces comptables que pour un lot validé."))

        AccountMove = self.env['account.move']

        # Regrouper les données par date puis par code comptable
        donnees_par_acccompte = {}
        for donnee in self.donnee_ids.filtered(lambda l: l.account_code):
            account_code = donnee.account_code
            if not account_code in donnees_par_acccompte:
                donnees_par_acccompte[account_code] = []

            donnees_par_acccompte[account_code].append(donnee)

        # Créer les pièces comptables par date
        _logger.warning(donnees_par_acccompte)
        move_vals = {
            'date': self.date_comptabilisation,
            'journal_id': self.journal_id.id,
            'ref': f"Import {self.name} - {self.date_comptabilisation}",
            'move_type': 'entry',
            'line_ids': [],
        }

        for key, account_groups in donnees_par_acccompte.items():
            # Créer une pièce comptable par date

            # Créer un mouvement comptable
            donnees = self._filtrer_lignes_par_centre_cout(account_groups)
            _logger.warning(donnees)
            if len(donnees) > 1:
                _logger.warning(key)
                for donnee in donnees:
                    _logger.warning(f"Le centre de cout {donnee.centre_cout} et le compte comptable est {donnee.account_code}" )

            AccountObj = self.env['account.account']

            account = AccountObj.search(
                [('code', '=', key), ('company_id', '=', self.company_id.id)],
                limit=1
            )

            if not account:
                raise UserError(_(f"Compte {key} non trouvé pour la société {self.company_id.name}"))
            lines = self._traiter_lignes_par_compte(account, donnees)
            if lines:
                for line in lines:
                    move_vals['line_ids'].append((0, 0, line))
        move = AccountMove.create(move_vals)
        self.write({
            'state': 'comptabilise',
            'pieces_ids': [(6, 0, move.ids)]
        })

    @api.depends("pieces_ids")
    def compute_details_line(self):
        self.ensure_one()
        self.detail_ids.unlink()
        details = {}
        for piece in self.pieces_ids:
            for line in piece.line_ids:
                account_code = line.account_id.code
                if not account_code in details:
                    details[account_code] = []
                details[account_code].append(line)
        if details:
            for key, donnees in details.items():
                vals = {
                    'account_code': key,
                    'total_debit': sum(line.debit for line in donnees),
                    'total_credit': sum(line.credit for line in donnees),
                    'lot_id': self.id
                }
                vals['balance'] = vals['total_credit'] - vals['total_debit']
                self.env['donnee.importee.detail'].create(vals)

    def _filtrer_lignes_par_centre_cout(self, donnees):
        """
        Filtre les lignes selon le critère de centre de coût:
        - Si une seule ligne pour un compte: conserver la ligne
        - Si plusieurs lignes: ne conserver que celles avec centre de coût
        """
        # Si une seule ligne, la conserver quoi qu'il arrive
        if len(donnees) == 1:
            return donnees

        # Pour plusieurs lignes, vérifier si certaines ont un centre de coût
        lignes_avec_centre_cout = [d for d in donnees if d.centre_cout]

        # Si des lignes ont un centre de coût, ne garder que celles-ci
        if lignes_avec_centre_cout:
            return lignes_avec_centre_cout

        # Si aucune ligne n'a de centre de coût, retourner toutes les lignes
        return donnees

    def _traiter_lignes_par_compte(self, account, donnees):
        """
        Traite les lignes pour un compte spécifique et crée les écritures correspondantes
        en tenant compte de la structure spécifique de DonneeImportee
        """
        if not donnees:
            return

        AccountMoveLine = self.env['account.move.line']
        AnalyticAccount = self.env['account.analytic.account']

        lines = []

        # Traiter chaque ligne individuellement pour respecter les sens débit/crédit
        for donnee in donnees:
            # Déterminer le débit et le crédit en fonction du sens
            debit = credit = 0.0
            if donnee.sens == 'D':
                debit = donnee.montant
            else:  # sens == 'C'
                credit = donnee.montant

            # Trouver le compte analytique correspondant au centre de coût si présent
            analytic_account_id = False
            if donnee.centre_cout:
                analytic_account = AnalyticAccount.search([
                    ('code', '=', donnee.centre_cout),
                    ('company_id', '=', self.company_id.id)
                ], limit=1)

                if analytic_account:
                    analytic_account_id = analytic_account
                else:
                    analytic_account_id = AnalyticAccount.create({
                        'company_id': self.company_id.id,
                        'name': donnee.centre_cout,
                        'code': donnee.centre_cout,
                        'plan_id': self.env['account.analytic.plan'].search([], limit=1).id,
                    })

            # Créer la ligne d'écriture
            line_vals = {
                'account_id': account.id,
                'name': donnee.libelle or donnee.operation or f"Import {self.name}",
                'debit': debit,
                'credit': credit,
            }

            # Ajouter le compte analytique si trouvé
            if analytic_account_id:
                # En Odoo 18, la configuration des comptes analytiques peut varier
                # Si vous utilisez la nouvelle structure analytique avec dimensions
                line_vals['analytic_distribution'] = {str(analytic_account_id.id): 100}

            _logger.warning(line_vals)
            #move_line = AccountMoveLine.create(line_vals)
            lines.append (line_vals)
        return lines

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

    #name = fields.Char("Opération")
    account_code = fields.Char("compte comptable")
    total_debit = fields.Float("Total Debit")
    total_credit = fields.Float("Total Credit")
    balance = fields.Float("Montant lignes cumul")
    lot_id = fields.Many2one("lot.import", "Lot")
    nb_line_debit = fields.Integer("Nombre de lines debit")
    nb_line_credit = fields.Integer("Nombre de lines credit")
