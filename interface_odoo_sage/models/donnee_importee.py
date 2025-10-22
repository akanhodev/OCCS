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
        readonly=False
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

    def _get_account(self, account_code):
        mappObj = self.env['pnm.mapping.setting']
        account_mapp = mappObj.search([('account_source', '=', account_code)])
        account = False
        if account_mapp:
            account = self.env['account.account'].search([('code', '=', account_mapp.account_destination),
                                                          ('company_id', '=', self.company_id.id)], limit=1)
        return account

    def generer_pieces_comptables(self):
        """
        Génère les pièces comptables (account.move) à partir des données importées.

        Cette fonction:
        1. Vérifie que le lot est dans l'état 'validé'
        2. Regroupe les données par code comptable
        3. Applique le filtrage par centre de coût pour chaque groupe de données
        4. Crée une seule pièce comptable regroupant toutes les écritures
        5. Met à jour l'état du lot à 'comptabilisé'

        Le regroupement se fait uniquement par compte comptable, toutes les écritures
        sont datées avec la date de comptabilisation définie dans le lot.
        """
        self.ensure_one()
        # Vérification que le lot est dans l'état requis
        if self.state != 'valide':
            raise UserError(_("Vous ne pouvez générer des pièces comptables que pour un lot validé."))

        AccountMove = self.env['account.move']

        # Regrouper les données par code comptable (sans regroupement par date)
        donnees_par_acccompte = {}
        # Ne traiter que les données avec un code comptable renseigné
        for donnee in self.donnee_ids.filtered(lambda l: l.account_code):
            account_code = donnee.account_code
            # Initialisation du tableau pour ce code de compte s'il n'existe pas encore
            if not account_code in donnees_par_acccompte:
                donnees_par_acccompte[account_code] = []
            # Ajout de la donnée au groupe correspondant à son code de compte
            donnees_par_acccompte[account_code].append(donnee)

        # Journalisation des regroupements pour debugging
        _logger.warning(donnees_par_acccompte)

        # Préparation des valeurs de base pour la pièce comptable
        move_vals = {
            'date': self.date_comptabilisation,  # Date unique pour toutes les écritures
            'journal_id': self.journal_id.id,
            'ref': f"Import {self.name} - {self.date_comptabilisation}",
            'move_type': 'entry',
            'line_ids': [],  # Les lignes seront ajoutées ultérieurement
        }

        # Traitement de chaque groupe par code comptable
        for key, account_groups in donnees_par_acccompte.items():
            # Application du filtrage par centre de coût sur le groupe de données
            donnees = self._filtrer_lignes_par_centre_cout(account_groups)
            _logger.warning(donnees)

            # Logging détaillé pour les cas avec plusieurs lignes (debugging)
            if len(donnees) > 1:
                _logger.warning(key)
                for donnee in donnees:
                    _logger.warning(
                        f"Le centre de cout {donnee.centre_cout} et le compte comptable est {donnee.account_code}")

            # Recherche du compte comptable correspondant au code
            account = self._get_account(key)

            # Vérification de l'existence du compte
            if not account:
                raise UserError(_(f"Compte {key} non trouvé pour la société {self.company_id.name}"))

            # Traitement des lignes pour ce compte et génération des valeurs pour les lignes d'écriture
            lines = self._traiter_lignes_par_compte(account, donnees)

            # Ajout des lignes générées à la pièce comptable en préparation
            if lines:
                for line in lines:
                    move_vals['line_ids'].append((0, 0, line))

        # Création effective de la pièce comptable avec toutes les lignes préparées
        move = AccountMove.create(move_vals)

        # Mise à jour de l'état du lot et association avec la pièce comptable créée
        self.write({
            'state': 'comptabilise',
            'pieces_ids': [(6, 0, move.ids)]
        })

    @api.depends("pieces_ids")
    def compute_details_line(self):
        """
        Calcule et crée les lignes de détail pour les pièces comptables générées.

        Cette fonction:
        1. Supprime les détails existants pour éviter les doublons
        2. Regroupe toutes les lignes comptables par code de compte
        3. Pour chaque code de compte, calcule les totaux (débit, crédit, balance)
        4. Crée une ligne de détail synthétique par code de compte

        La fonction est déclenchée automatiquement lorsque les pièces comptables (pieces_ids)
        sont modifiées grâce au décorateur @api.depends.
        """
        self.ensure_one()
        # Suppression des détails existants pour recalculer à partir de zéro
        self.detail_ids.unlink()

        # Dictionnaire pour regrouper les lignes par code de compte
        details = {}

        # Parcours de toutes les pièces comptables et de leurs lignes
        for piece in self.pieces_ids:
            for line in piece.line_ids:
                account_code = line.account_id.code
                # Initialisation de la liste pour ce code de compte s'il n'existe pas encore
                if not account_code in details:
                    details[account_code] = []
                # Ajout de la ligne à la liste correspondant à son code de compte
                details[account_code].append(line)

        # Création des lignes de détail si des données ont été trouvées
        if details:
            for key, donnees in details.items():
                # Préparation des valeurs pour la ligne de détail
                vals = {
                    'account_code': key,
                    'total_debit': sum(line.debit for line in donnees),  # Somme des débits
                    'total_credit': sum(line.credit for line in donnees),  # Somme des crédits
                    'lot_id': self.id
                }
                # Calcul de la balance (crédit - débit)
                vals['balance'] = vals['total_credit'] - vals['total_debit']

                # Création de la ligne de détail
                self.env['donnee.importee.detail'].create(vals)

    def _filtrer_lignes_par_centre_cout(self, donnees):
        """
        Filtre les lignes selon le critère de centre de coût:
        - Si une seule ligne pour un compte: conserver la ligne quelles que soient ses caractéristiques
        - Si plusieurs lignes pour un compte: ne conserver que celles avec centre de coût renseigné
        - Si aucune des lignes multiples n'a de centre de coût: retourner toutes les lignes

        :param donnees: Liste des données importées pour un même code comptable
        :type donnees: list(donnee.importee)
        :return: Liste filtrée des données à traiter
        :rtype: list(donnee.importee)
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
        en tenant compte de la structure spécifique de DonneeImportee.

        Cette fonction:
        1. Traite chaque ligne individuellement pour respecter le sens débit/crédit
        2. Recherche le compte analytique correspondant au centre de coût
        3. Crée les lignes d'écritures avec les montants et descriptions appropriés
        4. Met à jour l'état des données importées traitées

        :param move: Pièce comptable en cours de création
        :type move: account.move
        :param account: Compte comptable pour les lignes d'écriture
        :type account: account.account
        :param donnees: Liste des données importées filtrées pour ce compte
        :type donnees: list(donnee.importee)
        :param date: Date de l'écriture comptable
        :type date: datetime.date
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
            root_centre_cout = False
            if donnee.centre_cout:
                root_centre_cout = donnee.centre_cout[:3]
                centre_cout = donnee.centre_cout
                if root_centre_cout == 'XSA':
                    centre_cout = donnee.centre_cout[3:]
                _logger.warning(centre_cout)
                analytic_account = AnalyticAccount.search([
                    ('code', '=', centre_cout),
                    ('company_id', '=', self.company_id.id)
                ], limit=1)

                if analytic_account:
                    analytic_account_id = analytic_account
                else:
                    root_analytic_account = centre_cout.split(' ')[0]
                    _logger.warning(len(root_analytic_account))
                    if len(root_analytic_account) > 3:
                        analytic_account_id = AnalyticAccount.create({
                            'company_id': self.company_id.id,
                            'name': centre_cout,
                            'code': centre_cout,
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
                if root_centre_cout == 'XSA':
                    line_vals['partner_id'] = analytic_account_id.partner_id.id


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
