# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class PVFournisseur(models.Model):
    _name = 'pv.fournisseur'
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
        'pv_id',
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
    
    # State pour Client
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
    @api.model
    def default_get(self, fields_list):
        """Prend en compte context['default_type_pv'] fourni par la vue pour préremplir type_pv."""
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
    
    # Champs de validation
    manager_id = fields.Many2one(
        'res.users',
        string='Manager Projets',
        tracking=True
    )
    date_validation_manager = fields.Datetime(
        string='Date Validation Manager',
        readonly=True
    )
    
    senior_manager_id = fields.Many2one(
        'res.users',
        string='Senior Manager',
        tracking=True
    )
    date_validation_senior = fields.Datetime(
        string='Date Validation Senior',
        readonly=True
    )
    
    achat_id = fields.Many2one(
        'res.users',
        string='Responsable Achats',
        tracking=True
    )
    date_validation_achat = fields.Datetime(
        string='Date Validation Achats',
        readonly=True
    )
    
    facturation_id = fields.Many2one(
        'res.users',
        string='Responsable Facturation',
        tracking=True
    )
    date_validation_facturation = fields.Datetime(
        string='Date Validation Facturation',
        readonly=True
    )
    
    # Traçabilité
    validation_line_ids = fields.One2many(
        'pv.validation.line',
        'pv_id',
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
    
    @api.model
    def create(self, vals):
        if vals.get('name', _('Nouveau')) == _('Nouveau'):
            vals['name'] = self.env['ir.sequence'].next_by_code('pv.fournisseur') or _('Nouveau')
        return super(PVFournisseur, self).create(vals)
    
    def _create_validation_line(self, action, user_id, commentaire=''):
        """Crée une ligne de traçabilité de validation"""
        current_state = self._get_current_state()
        if self.type_pv == 'fournisseur':
            self.env['pv.validation.line'].create({
                'pv_id': self.id,
                'user_id': user_id,
                'action': action,
                'state_from': current_state,
                'commentaire': commentaire,
                'date': fields.Datetime.now()
            })
        else:
            self.env['pv.validation.line'].create({
                'pv_id': self.id,
                'user_id': user_id,
                'action': action,
                'state_from_client': current_state,
                'commentaire': commentaire,
                'date': fields.Datetime.now()
            })
    
    def action_soumettre(self):
        """Soumettre le PV pour validation"""
        for record in self:
            current_state = record._get_current_state()
            if current_state != 'brouillon':
                raise UserError(_("Seuls les PV en brouillon peuvent être soumis."))
            
            record._set_state('soumis')
            record._create_validation_line('soumettre', self.env.user.id)
            record._send_notification('soumis')
        
        return True
    
    def action_valider_manager(self):
        """Validation par le Manager Projets"""
        for record in self:
            current_state = record._get_current_state()
            if current_state != 'soumis':
                raise UserError(_("Le PV doit être en statut 'Soumis' pour être validé."))
            
            if not self.env.user.has_group('pv_recipe.group_pv_manager'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record._set_state('valide_manager')
            record.write({
                'manager_id': self.env.user.id,
                'date_validation_manager': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Manager Projets')
            record._send_notification('valide_manager')
        
        return True
    
    def action_valider_senior(self):
        """Validation par le Senior Manager"""
        for record in self:
            current_state = record._get_current_state()
            if current_state != 'valide_manager':
                raise UserError(_("Le PV doit être validé par le Manager Projets d'abord."))
            if not self.env.user.has_group('pv_recipe.group_pv_senior_manager'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record._set_state('valide_senior')
            record.write({
                'senior_manager_id': self.env.user.id,
                'date_validation_senior': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Senior Manager')
            record._send_notification('valide_senior')
        
        return True
    
    def action_valider_achat(self):
        """Validation finale par les Achats (pour fournisseur uniquement)"""
        for record in self:
            if record.type_pv != 'fournisseur':
                raise UserError(_("Cette action est réservée aux PV Fournisseur."))
            
            if record.state != 'valide_senior':
                raise UserError(_("Le PV doit être validé par le Senior Manager d'abord."))
            
            if not self.env.user.has_group('pv_recipe.group_pv_achat'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record.write({
                'state': 'valide_achat',
                'achat_id': self.env.user.id,
                'date_validation_achat': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Achats - Déblocage facture')
            record._debloquer_factures()
            record._send_notification('valide_achat')
        
        return True
    
    def action_valider_facturation(self):
        """Validation par la Facturation (pour client uniquement)"""
        for record in self:
            if record.type_pv != 'client':
                raise UserError(_("Cette action est réservée aux PV Client."))
            
            if record.state_client != 'valide_senior':
                raise UserError(_("Le PV doit être validé par le Senior Manager d'abord."))
            
            if not self.env.user.has_group('pv_recipe.group_pv_facturation'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record.write({
                'state_client': 'valide_facturation',
                'facturation_id': self.env.user.id,
                'date_validation_facturation': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Facturation')
            record._send_notification('valide_facturation')
        
        return True
    
    def action_signer(self):
        """Signer le PV Client"""
        for record in self:
            if record.type_pv != 'client':
                raise UserError(_("Cette action est réservée aux PV Client."))
            
            if record.state_client != 'valide_facturation':
                raise UserError(_("Le PV doit être validé par la Facturation d'abord."))
            
            record.write({'state_client': 'valide_signe'})
            record._create_validation_line('signer', self.env.user.id, 'PV Signé')
            record._send_notification('valide_signe')
        
        return True
    
    def action_rejeter(self):
        """Rejeter le PV"""
        self.ensure_one()
        current_state = self._get_current_state()
        
        # Vérifier les droits selon l'état actuel
        if current_state == 'soumis' and not self.env.user.has_group('pv_recipe.group_pv_manager'):
            raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
        elif current_state == 'valide_manager' and not self.env.user.has_group('pv_recipe.group_pv_senior_manager'):
            raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
        elif current_state == 'valide_senior':
            if self.type_pv == 'fournisseur' and not self.env.user.has_group('pv_recipe.group_pv_achat'):
                raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
            elif self.type_pv == 'client' and not self.env.user.has_group('pv_recipe.group_pv_facturation'):
                raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
        
        return {
            'name': _('Motif de Rejet'),
            'type': 'ir.actions.act_window',
            'res_model': 'pv.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_pv_id': self.id,
            }
        }
    
    def confirmer_rejet(self, motif):
        """Confirmer le rejet avec motif"""
        self.ensure_one()
        
        if not motif:
            raise ValidationError(_("Le motif de rejet est obligatoire."))
        
        self._set_state('rejete')
        self.write({'motif_rejet': motif})
        self._create_validation_line('rejeter', self.env.user.id, motif)
        self._send_notification('rejete')
        
        return True
    
    def action_remettre_brouillon(self):
        """Remettre en brouillon (pour l'initiateur après rejet)"""
        for record in self:
            current_state = record._get_current_state()
            if current_state != 'rejete':
                raise UserError(_("Seuls les PV rejetés peuvent être remis en brouillon."))
            
            if record.initiateur_id != self.env.user:
                raise UserError(_("Seul l'initiateur peut remettre le PV en brouillon."))
            
            record._set_state('brouillon')
            record.write({'motif_rejet': False})
            record._create_validation_line('remettre_brouillon', self.env.user.id)
        
        return True
    
    def action_cloturer(self):
        """Clôturer le PV"""
        for record in self:
            current_state = record._get_current_state()
            
            if record.type_pv == 'fournisseur' and current_state != 'valide_achat':
                raise UserError(_("Le PV Fournisseur doit être validé par les Achats pour être clôturé."))
            elif record.type_pv == 'client' and current_state != 'valide_signe':
                raise UserError(_("Le PV Client doit être signé pour être clôturé."))
            
            record._set_state('cloture')
            record._create_validation_line('cloturer', self.env.user.id, 'Clôture automatique')
        
        return True
    
    def _debloquer_factures(self):
        """Débloquer les factures liées au PV"""
        for record in self:
            for invoice in record.invoice_ids:
                if invoice.state == 'draft':
                    invoice.message_post(
                        body=_("Facture débloquée suite à la validation du PV %s") % record.name
                    )
    
    def _send_notification(self, state):
        """Envoyer les notifications selon l'état"""
        self.ensure_one()
        
        # Mapping des états vers les groupes à notifier
        notification_map = {
            'soumis': 'pv_recipe.group_pv_manager',
            'valide_manager': 'pv_recipe.group_pv_senior_manager',
            'valide_senior': 'pv_recipe.group_pv_achat' if self.type_pv == 'fournisseur' else 'pv_recipe.group_pv_facturation',
            'valide_achat': 'account.group_account_invoice',
            'valide_facturation': False,  # Notification client pour signature
            'valide_signe': False,  # Notification interne
            'rejete': False  # Notification à l'initiateur
        }
        
        if state in notification_map:
            if state == 'rejete':
                self.message_post(
                    body=_("Votre PV a été rejeté. Motif: %s") % self.motif_rejet,
                    partner_ids=[self.initiateur_id.partner_id.id]
                )
            else:
                group_xml_id = notification_map[state]
                if group_xml_id:
                    group = self.env.ref(group_xml_id, raise_if_not_found=False)
                    if group:
                        partner_ids = group.users.mapped('partner_id').ids
                        self.message_post(
                            body=_("Un nouveau PV nécessite votre validation: %s") % self.name,
                            partner_ids=partner_ids
                        )
class DescriptionTravaux(models.Model):
    _name = 'pv.description.travaux'
    _description = 'Description des Travaux du PV'
    
    pv_id = fields.Many2one(
        'pv.fournisseur',
        string='PV Fournisseur',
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
    pv_client_count  = fields.Integer(
        string='PV Client',
        compute='_compute_total_pv',
        store=False
    )

    @api.depends()
    def _compute_total_pv(self):
        for project in self:
            pv_model = self.env['pv.fournisseur']
            project.pv_fournisseur_count = pv_model.search_count([
                ('project_id', '=', project.id),
                ('type_pv', '=', 'fournisseur')
            ])
            project.pv_client_count = pv_model.search_count([
                ('project_id', '=', project.id),
                ('type_pv', '=', 'client')
            ])
            
    from odoo import models, api

class Project(models.Model):
    _inherit = 'project.project'

    # Actions pour afficher les PV liés
    def action_open_pv_fournisseur_linkedProject(self):
        """Ouvre la liste des PV Fournisseur liés au projet."""
        self.ensure_one()
        return {
            'name': 'PV Fournisseur',
            'type': 'ir.actions.act_window',
            'res_model': 'pv.fournisseur',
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
            'res_model': 'pv.fournisseur',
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
            'res_model': 'pv.fournisseur',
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
            'res_model': 'pv.fournisseur',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_project_id': self.id,
                'default_type_pv': 'client',
                'default_partner_id_client': self.partner_id.id,
            },
        }

