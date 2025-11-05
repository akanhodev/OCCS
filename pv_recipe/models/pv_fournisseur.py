# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import logging

_logger = logging.getLogger(__name__)

class PVFournisseur(models.Model):
    _name = 'pv.recipe'
    _description = 'Procès-Verbal Fournisseur'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_creation desc'

    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau')
    )
    
    type_pv = fields.Selection([
        ('fournisseur', 'Fournisseur'),
        ('client', 'Client'),
    ], string='Type de PV', required=True)
    
    partner_id_fournisseur = fields.Many2one(
        'res.partner',
        string='Fournisseur',
        domain=[('supplier_rank', '>', 0)]
    )
    partner_id_client = fields.Many2one(
        'res.partner',
        string='Client',
        domain=[('customer_rank', '>', 0)]
    )
    
    picking_in_id = fields.Many2one(
        'stock.picking',
        string='Bon de Réception',
        domain="[('picking_type_id.code', '=', 'incoming')]",
    )
    
    picking_out_id = fields.Many2one(
        'stock.picking',
        string='Bon de Livraison',
        domain="[('picking_type_id.code', '=', 'outgoing')]",
    )
    
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Bon de Commande',
        tracking=True
    )
    
    project_id = fields.Many2one(
        'project.project',
        string='Projet',
        tracking=True
    )
    
    date_creation = fields.Datetime(
        string='Date de Création',
        default=fields.Datetime.now,
        required=True,
        readonly=True
    )
    
    date_reception = fields.Date(
        string='Date de Réception',
        required=True,
        tracking=True
    )
    
    initiateur_id = fields.Many2one(
        'res.users',
        string='Initiateur',
        default=lambda self: self.env.user,
        required=True,
        readonly=True
    )
    
    descriptionTravaux = fields.One2many(
        'pv.description.travaux',
        'pv_recipe_id',
        string='Descriptions des Travaux',
        tracking=True
    )
    
    reserves = fields.Text(
        string='Réserves / Commentaires',
        tracking=True
    )
    
    # State pour Fournisseur
    state = fields.Selection([
        ('brouillon', 'Brouillon'),
        ('soumis', 'Soumis'),
        ('valide_manager', 'Validé Manager Projets'),
        ('valide_senior', 'Validé Senior Manager'),
        ('valide_achat', 'Validé Achats'),
        ('cloture', 'Clôturé'),
        ('rejete', 'Rejeté')
    ], string='Statut Fournisseur', default='brouillon', required=True, tracking=True)

    state_client = fields.Selection([
        ('brouillon', 'Brouillon'),
        ('soumis', 'Soumis'),
        ('valide_manager', 'Validé Manager Projets'),
        ('valide_senior', 'Validé Senior Manager'),
        ('valide_facturation', 'Validé Facturation'),
        ('valide_signe', 'Signé'),
        ('cloture', 'Clôturé'),
        ('rejete', 'Rejeté')
    ], string='Statut Client', default='brouillon', required=True, tracking=True)
    
    motif_rejet = fields.Text(
        string='Motif de Rejet',
        tracking=True
    )
    
    # Champs de validation
    manager_id = fields.Many2one('res.users', string='Manager Projets', tracking=True)
    date_validation_manager = fields.Datetime(string='Date Validation Manager', readonly=True)
    
    senior_manager_id = fields.Many2one('res.users', string='Senior Manager', tracking=True)
    date_validation_senior = fields.Datetime(string='Date Validation Senior', readonly=True)
    
    achat_id = fields.Many2one('res.users', string='Responsable Achats', tracking=True)
    date_validation_achat = fields.Datetime(string='Date Validation Achats', readonly=True)
    
    facturation_id = fields.Many2one('res.users', string='Responsable Facturation', tracking=True)
    date_validation_facturation = fields.Datetime(string='Date Validation Facturation', readonly=True)
    
    # Traçabilité
    validation_line_ids = fields.One2many(
        'pv.validation.line',
        'pv_recipe_id',
        string='Historique de Validation',
        readonly=True
    )
    
    # Champs liés à la facturation
    invoice_ids = fields.Many2many(
        'account.move',
        string='Factures',
        domain=[('move_type', '=', 'in_invoice')]
    )
    
    amount_total = fields.Monetary(
        string='Montant Total',
        currency_field='currency_id',
        tracking=True
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        string='Devise',
        default=lambda self: self.env.company.currency_id
    )
    
    penalites = fields.Monetary(
        string='Pénalités',
        currency_field='currency_id',
        tracking=True
    )
    
    is_locked = fields.Boolean(
        string='Verrouillé',
        compute='_compute_is_locked',
        store=True
    )
    
    # ===== NOUVEAUX CHAMPS POUR WORKFLOW =====
    flow_id = fields.Many2one(
        "workflow.model", 
        "Workflow", 
        compute="_get_workflow_validation",
        store=False
    )
    
    check_validation = fields.Boolean(
        "Peut Valider", 
        default=False, 
        compute="_check_validation"
    )
    
    final_state = fields.Boolean(
        string="État Final", 
        default=False
    )
    
    @api.depends('state', 'state_client', 'type_pv')
    def _compute_is_locked(self):
        for record in self:
            if record.type_pv == 'fournisseur':
                record.is_locked = record.state in ['valide_achat', 'cloture']
            else:
                record.is_locked = record.state_client in ['valide_signe', 'cloture']
    
    def _get_current_state(self):
        """Retourne le state approprié selon le type de PV"""
        self.ensure_one()
        return self.state if self.type_pv == 'fournisseur' else self.state_client
    
    def _set_state(self, new_state):
        """Met à jour le state approprié selon le type de PV"""
        self.ensure_one()
        if self.type_pv == 'fournisseur':
            self.state = new_state
        else:
            self.state_client = new_state
    
    # ===== MÉTHODES WORKFLOW =====
    def _get_workflow_validation(self):
        """Récupère le workflow configuré pour ce modèle"""
        wrkflw_obj = self.env['workflow.model']
        for res in self:
            # Recherche du workflow basé sur le type de PV
            state_field = 'state' if res.type_pv == 'fournisseur' else 'state_client'
            workflow = wrkflw_obj.search([
                ('model_id.model', '=', self._name),
                ('state_field', '=', state_field)
            ], limit=1)
            res.flow_id = workflow
    
    def _check_validation(self):
        """Vérifie si l'utilisateur a les droits pour valider"""
        for res in self:
            current_state = res._get_current_state()
            _logger.info(f"Vérification des droits pour l'état: {current_state}")
            
            res.check_validation = True
            
            if not res.flow_id:
                return
            
            transition = res.flow_id.get_transition(res.flow_id, current_state)
            
            if transition:
                user_groups_ids = self.env.user.groups_id.ids
                if transition.allowed_groups and not any(
                    group.id in user_groups_ids for group in transition.allowed_groups
                ):
                    res.check_validation = False
                    _logger.warning(f"Utilisateur sans droits pour l'état {current_state}")
    
    @api.model
    def create(self, vals):
        if vals.get('name', _('Nouveau')) == _('Nouveau'):
            vals['name'] = self.env['ir.sequence'].next_by_code('pv.recipe') or _('Nouveau')
        return super(PVFournisseur, self).create(vals)
    
    @api.model
    def default_get(self, fields_list):
        """Prend en compte context['default_type_pv']"""
        res = super(PVFournisseur, self).default_get(fields_list)
        ctx = self.env.context or {}
        default_type = ctx.get('default_type_pv')
        if default_type in ('fournisseur', 'client'):
            res['type_pv'] = default_type
        return res
    
    @api.onchange('purchase_order_id')
    def _onchange_purchase_order_id(self):
        if self.purchase_order_id:
            self.amount_total = self.purchase_order_id.amount_total
            self.project_id = self.purchase_order_id.project_id.id
            if self.type_pv == 'fournisseur':
                self.partner_id_fournisseur = self.purchase_order_id.partner_id.id
            elif self.type_pv == 'client':
                self.partner_id_client = self.purchase_order_id.partner_id.id
    
    def _create_validation_line(self, action, user_id, commentaire=''):
        """Crée une ligne de traçabilité de validation"""
        current_state = self._get_current_state()
        if self.type_pv == 'fournisseur':
            self.env['pv.validation.line'].create({
                'pv_recipe_id': self.id,
                'user_id': user_id,
                'action': action,
                'state_from': current_state,
                'commentaire': commentaire,
                'date': fields.Datetime.now()
            })
        else:
            self.env['pv.validation.line'].create({
                'pv_recipe_id': self.id,
                'user_id': user_id,
                'action': action,
                'state_from_client': current_state,
                'commentaire': commentaire,
                'date': fields.Datetime.now()
            })
    
    def validate_pv_and_submit(self):
        """Méthode principale de validation utilisant le workflow"""
        for res in self:
            current_state = res._get_current_state()
            _logger.info(f"État actuel: {current_state}, Type: {res.type_pv}")
            
            # Récupération du contexte pour déterminer l'action
            action_type = self.env.context.get('action_type', 'progress')
            _logger.info(f"Action demandée: {action_type}")
            
            # Gestion des actions spéciales
            if action_type == 'reject':
                res._handle_reject_action()
                continue
            elif action_type == 'reset_to_brouillon':
                res._handle_reset_to_brouillon_action()
                continue
            
            # Progression normale via workflow
            if not res.flow_id:
                _logger.warning("Aucun workflow configuré, utilisation de la progression simple")
                res._simple_state_progression()
                continue
            
            try:
                transition_obj = self.env['workflow.transition']
                transition = transition_obj.search([
                    ('workflow_id', '=', res.flow_id.id),
                    ('from_state.code', '=', current_state)
                ], limit=1)
                
                if not transition:
                    _logger.warning(f"Aucune transition trouvée pour l'état {current_state}")
                    res._simple_state_progression()
                    continue
                
                # Mise à jour de l'état
                if transition.to_state and transition.to_state.code:
                    old_state = current_state
                    old_state_label = res._get_state_label(old_state)  # Récupère le libellé de l'ancien état
                    
                    res._set_state(transition.to_state.code)
                    
                    # Mise à jour des champs de validation
                    res._update_validation_fields(transition.to_state.code)
                    
                    new_state = res._get_current_state()
                    new_state_label = res._get_state_label(new_state)  # Récupère le libellé du nouvel état
                    
                    # Vérifier si c'est l'état final
                    if transition.to_state.code == 'cloture':
                        res.final_state = True
                        res._execute_final_pv_actions()
                    
                    _logger.info(f"Transition: {old_state_label} -> {new_state_label}")
                    
                    # Créer la ligne de traçabilité avec les libellés
                    res._create_validation_line(
                        'valider', 
                        self.env.user.id, 
                        f'Transition de {old_state_label} vers {new_state_label}'
                    )
                    
                    # Gestion des notifications
                    if hasattr(transition, 'send_notification') and transition.send_notification:
                        res._manage_pv_notification(transition)
                    
                    if hasattr(transition, 'send_email') and transition.send_email:
                        res._manage_pv_email(transition)
                else:
                    raise ValidationError("Transition invalide: état cible manquant")
                    
            except Exception as e:
                _logger.error(f"Erreur lors du traitement du workflow: {e}")
                res._simple_state_progression()
    
    
    def _get_state_label(self, state_value):
        """Retourne le libellé d'un état à partir de sa valeur technique"""
        self.ensure_one()
        
        if self.type_pv == 'fournisseur':
            state_selection = dict(self._fields['state'].selection)
        else:
            state_selection = dict(self._fields['state_client'].selection)
        
        return state_selection.get(state_value, state_value)
    def _update_validation_fields(self, new_state):
        """Met à jour les champs de validation selon le nouvel état"""
        self.ensure_one()
        
        if new_state == 'valide_manager':
            self.write({
                'manager_id': self.env.user.id,
                'date_validation_manager': fields.Datetime.now()
            })
        elif new_state == 'valide_senior':
            self.write({
                'senior_manager_id': self.env.user.id,
                'date_validation_senior': fields.Datetime.now()
            })
        elif new_state == 'valide_achat':
            self.write({
                'achat_id': self.env.user.id,
                'date_validation_achat': fields.Datetime.now()
            })
            self._debloquer_factures()
        elif new_state == 'valide_facturation':
            self.write({
                'facturation_id': self.env.user.id,
                'date_validation_facturation': fields.Datetime.now()
            })
    
    def _simple_state_progression(self):
        """Progression simple d'état sans workflow complexe"""
        if self.type_pv == 'fournisseur':
            state_progression = {
                'brouillon': 'soumis',
                'soumis': 'valide_manager',
                'valide_manager': 'valide_senior',
                'valide_senior': 'valide_achat',
                'valide_achat': 'cloture'
            }
        else:  # client
            state_progression = {
                'brouillon': 'soumis',
                'soumis': 'valide_manager',
                'valide_manager': 'valide_senior',
                'valide_senior': 'valide_facturation',
                'valide_facturation': 'valide_signe',
                'valide_signe': 'cloture'
            }
        
        current_state = self._get_current_state()
        
        if current_state in state_progression:
            old_state = current_state
            self._set_state(state_progression[current_state])
            self._update_validation_fields(self._get_current_state())
            _logger.info(f"Progression simple: {old_state} -> {self._get_current_state()}")
            
            if self._get_current_state() == 'cloture':
                self.final_state = True
                self._execute_final_pv_actions()
        elif current_state in ('cloture', 'rejete'):
            _logger.warning(f"Aucune progression possible depuis l'état final '{current_state}'")
        else:
            raise ValidationError(f"État '{current_state}' non reconnu dans la progression")
    
    def handle_reject_action(self):
        """Gestion du rejet"""
        current_state = self._get_current_state()
        
        if current_state not in ('soumis', 'valide_manager', 'valide_senior', 'valide_facturation'):
            raise ValidationError("Le rejet n'est possible que depuis certains états de validation")
        
        return {
            'name': _('Motif de Rejet'),
            'type': 'ir.actions.act_window',
            'res_model': 'pv.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_pv_recipe_id': self.id,
            }
        }
    
    def confirmer_rejet(self, motif):
        """Confirmer le rejet avec motif"""
        self.ensure_one()
        
        if not motif:
            raise ValidationError(_("Le motif de rejet est obligatoire."))
        
        old_state = self._get_current_state()
        self._set_state('rejete')
        self.write({
            'motif_rejet': motif,
            'final_state': False
        })
        self._create_validation_line('rejeter', self.env.user.id, motif)
        self._send_rejection_notification(motif)
        
        _logger.info(f"Rejet: {old_state} -> rejete")
        return True
    
    def handle_reset_to_brouillon_action(self):
        """Gestion de la remise en brouillon"""
        current_state = self._get_current_state()
        
        if current_state != 'rejete':
            raise ValidationError("La remise en brouillon n'est possible que depuis l'état 'Rejeté'")
        
        if self.initiateur_id != self.env.user:
            raise UserError(_("Seul l'initiateur peut remettre le PV en brouillon."))
        
        old_state = current_state
        self._set_state('brouillon')
        self.write({
            'motif_rejet': False,
            'final_state': False
        })
        self._reset_pv_data()
        self._create_validation_line('remettre_brouillon', self.env.user.id)
        
        _logger.info(f"Remise en brouillon: {old_state} -> brouillon")
    
    def _manage_pv_notification(self, transition):
        """Gère les notifications lors des transitions"""
        new_state = self._get_current_state()
        try:
            self.message_post(
                body=f"Transition effectuée vers l'état: {self._get_state_label(new_state)}",
                subject="Changement d'état PV",
                message_type='notification'
            )
        except Exception as e:
            _logger.error(f"Erreur lors de l'envoi de notification: {e}")
    
    def _manage_pv_email(self, transition):
        """Gère l'envoi d'emails lors des transitions"""
        try:
            _logger.info(f"Email envoyé pour la transition: {transition.name if hasattr(transition, 'name') else 'transition'}")
        except Exception as e:
            _logger.error(f"Erreur lors de l'envoi d'email: {e}")
    
    def _execute_final_pv_actions(self):
        """Exécute les actions finales quand le PV atteint l'état 'cloture'"""
        try:
            _logger.info(f"Exécution des actions finales pour le PV: {self.name}")
            self.final_state = True
        except Exception as e:
            _logger.error(f"Erreur lors de l'exécution des actions finales: {e}")
    
    def _send_rejection_notification(self, motif):
        """Envoie une notification en cas de rejet"""
        try:
            self.message_post(
                body=f"Le PV a été rejeté. Motif: {motif}",
                subject="Rejet du PV",
                message_type='notification',
                partner_ids=[self.initiateur_id.partner_id.id]
            )
        except Exception as e:
            _logger.error(f"Erreur lors de l'envoi de la notification de rejet: {e}")
    
    def _reset_pv_data(self):
        """Nettoie les données lors de la remise en brouillon"""
        try:
            self.write({
                'final_state': False,
                'manager_id': False,
                'date_validation_manager': False,
                'senior_manager_id': False,
                'date_validation_senior': False,
                'achat_id': False,
                'date_validation_achat': False,
                'facturation_id': False,
                'date_validation_facturation': False,
            })
        except Exception as e:
            _logger.error(f"Erreur lors de la réinitialisation des données: {e}")
    
    def _debloquer_factures(self):
        """Débloquer les factures liées au PV"""
        for record in self:
            for invoice in record.invoice_ids:
                if invoice.state == 'draft':
                    invoice.message_post(
                        body=_("Facture débloquée suite à la validation du PV %s") % record.name
                    )
    
    # ===== ACTIONS APPELÉES DEPUIS LES BOUTONS =====
    def action_soumettre(self):
        """Soumettre le PV pour validation"""
        return self.validate_pv_and_submit()
    
    def action_valider_manager(self):
        """Validation par le Manager Projets"""
        if not self.env.user.has_group('pv_recipe.group_pv_manager'):
            raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
        return self.validate_pv_and_submit()
    
    def action_valider_senior(self):
        """Validation par le Senior Manager"""
        if not self.env.user.has_group('pv_recipe.group_pv_senior_manager'):
            raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
        return self.validate_pv_and_submit()
    
    def action_valider_achat(self):
        """Validation finale par les Achats"""
        if not self.env.user.has_group('pv_recipe.group_pv_achat'):
            raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
        return self.validate_pv_and_submit()
    
    def action_valider_facturation(self):
        """Validation par la Facturation"""
        if not self.env.user.has_group('pv_recipe.group_pv_facturation'):
            raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
        return self.validate_pv_and_submit()
    
    def action_signer(self):
        """Signer le PV Client"""
        return self.validate_pv_and_submit()
    
    def action_rejeter(self):
        """Rejeter le PV"""
        return self.with_context(action_type='reject').validate_pv_and_submit()
    
    def action_remettre_brouillon(self):
        """Remettre en brouillon"""
        return self.with_context(action_type='reset_to_brouillon').validate_pv_and_submit()
    
    def action_cloturer(self):
        """Clôturer le PV"""
        return self.validate_pv_and_submit()
    
    @api.model
    def action_open_dynamic_pv_fournisseur_view(self):
        user = self.env.user
        domain_parts = []  # on construira plusieurs domaines à combiner avec OR

        # Chef de projet → voit tout ce qui est en 'valide_manager'
        if user.has_group('pv_recipe.group_pv_manager'):
            domain_parts.append([ ('state', '=', 'soumis' )])

        # Chef de projet senior → voit tout ce qui est en 'valide_senior'
        if user.has_group('pv_recipe.group_pv_senior_manager'):
            domain_parts.append([('state', '=', 'valide_manager')])

        # Responsable Achats → voit tout ce qui est en 'valide_achat'
        if user.has_group('pv_recipe.group_pv_achat'):
            domain_parts.append([('state', 'in', ['valide_achat', 'valide_senior'])])
            
        # Combiner tous les domaines avec un OU logique
        if domain_parts:
            from odoo.osv.expression import OR
            domain = OR(domain_parts)
        else:
            # Aucun groupe spécifique : il ne voit que ses propres notes
            domain = [('user_id', '=', user.id)]

        return {
            'type': 'ir.actions.act_window',
            'name': 'Validation PV Fournisseur',
            'res_model': 'pv.recipe',
            'view_mode': 'tree,form',
            'domain': domain,
            'context': {'create': False},
        }
    # Dans le fichier pv_fournisseur.py, ajouter cette méthode dans la classe PVFournisseur

    @api.model
    def action_open_dynamic_pv_client_view(self):
        """Vue dynamique pour la validation des PV Client selon les groupes de l'utilisateur"""
        user = self.env.user
        domain_parts = []  # on construira plusieurs domaines à combiner avec OR

        # Chef de projet senior → voit tout ce qui est en 'valide_manager' et 'cloture'
        if user.has_group('pv_recipe.group_pv_senior_manager'):
            domain_parts.append([('state_client', 'in', ['valide_manager', 'valide_facturation', 'valide_signe', ])])

        # Responsable Facturation → voit 'valide_senior' et 'valide_facturation'
        # (hérite aussi de group_pv_manager donc verra aussi 'soumis', 'valide_facturation', 'valide_signe')
        if user.has_group('pv_recipe.group_pv_facturation'):
            domain_parts.append([('state_client', 'in', ['valide_senior', 'valide_facturation'])])
        
        # Chef de projet → voit 'soumis', 'valide_facturation' et 'valide_signe'
        # (on teste en dernier car facturation hérite de manager)
        elif user.has_group('pv_recipe.group_pv_manager'):
            domain_parts.append([('state_client', '=', 'soumis')])
        # Combiner tous les domaines avec un OU logique
        if domain_parts:
            from odoo.osv.expression import OR
            domain = OR(domain_parts)
            # Ajouter le filtre sur type_pv = 'client'
            domain = ['&', ('type_pv', '=', 'client')] + domain
        else:
            # Aucun groupe spécifique : il ne voit que ses propres PV
            domain = [
                ('type_pv', '=', 'client'),
                ('initiateur_id', '=', user.id)
            ]

        return {
            'type': 'ir.actions.act_window',
            'name': 'Validation PV Client',
            'res_model': 'pv.recipe',
            'view_mode': 'tree,form',
            'domain': domain,
            'context': {
                'create': False,
                'default_type_pv': 'client'
            },
        }



class DescriptionTravaux(models.Model):
    _name = 'pv.description.travaux'
    _description = 'Description des Travaux du PV'
    
    pv_recipe_id = fields.Many2one(
        'pv.recipe',
        string='PV de Recette',
        required=True,
        ondelete='cascade'
    )
    
    description = fields.Text(
        string='Description des Travaux',
        required=True
    )


class Project(models.Model):
    _inherit = 'project.project'

    pv_fournisseur_count = fields.Integer(
        string='PV Fournisseur',
        compute='_compute_total_pv',
        store=False
    )
    pv_client_count = fields.Integer(
        string='PV Client',
        compute='_compute_total_pv',
        store=False
    )

    @api.depends()
    def _compute_total_pv(self):
        for project in self:
            pv_model = self.env['pv.recipe']
            project.pv_fournisseur_count = pv_model.search_count([
                ('project_id', '=', project.id),
                ('type_pv', '=', 'fournisseur')
            ])
            project.pv_client_count = pv_model.search_count([
                ('project_id', '=', project.id),
                ('type_pv', '=', 'client')
            ])
    
    def action_open_pv_fournisseur_linkedProject(self):
        """Ouvre la liste des PV Fournisseur liés au projet."""
        self.ensure_one()
        return {
            'name': 'PV Fournisseur',
            'type': 'ir.actions.act_window',
            'res_model': 'pv.recipe',
            'view_mode': 'tree,form',
            'domain': [
                ('project_id', '=', self.id),
                ('type_pv', '=', 'fournisseur')
            ],
            'context': {
                'default_project_id': self.id,
                'default_type_pv': 'fournisseur'
            },
        }

    def action_open_pv_client_linkedProject(self):
        """Ouvre la liste des PV Client liés au projet."""
        self.ensure_one()
        return {
            'name': 'PV Client',
            'type': 'ir.actions.act_window',
            'res_model': 'pv.recipe',
            'view_mode': 'tree,form',
            'domain': [
                ('project_id', '=', self.id),
                ('type_pv', '=', 'client')
            ],
            'context': {
                'default_project_id': self.id,
                'default_type_pv': 'client'
            },
        }
    
    def action_create_pv_fournisseur(self):
        """Crée un PV Fournisseur lié au projet."""
        self.ensure_one()
        return {
            'name': 'Créer PV Fournisseur',
            'type': 'ir.actions.act_window',
            'res_model': 'pv.recipe',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_project_id': self.id,
                'default_type_pv': 'fournisseur',
                'default_partner_id_fournisseur': self.partner_id.id,
            },
        }

    def action_create_pv_client(self):
        """Crée un PV Client lié au projet."""
        self.ensure_one()
        return {
            'name': 'Créer PV Client',
            'type': 'ir.actions.act_window',
            'res_model': 'pv.recipe',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_project_id': self.id,
                'default_type_pv': 'client',
                'default_partner_id_client': self.partner_id.id,
            },
        }
        
   