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
    
    picking_id = fields.Many2one(
        'stock.picking',
        string='Bon de Réception',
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
    
    description = fields.Text(
        string='Description',
        tracking=True
    )
    
    reserves = fields.Text(
        string='Réserves / Commentaires',
        tracking=True
    )
    
    state = fields.Selection([
        ('brouillon', 'Brouillon'),
        ('soumis', 'Soumis'),
        ('valide_manager', 'Validé Manager Projets'),
        ('valide_senior', 'Validé Senior Manager'),
        ('valide_achat', 'Validé Achats'),
        ('cloture', 'Clôturé'),
        ('rejete', 'Rejeté')
    ], string='Statut', default='brouillon', required=True, tracking=True)
    
    motif_rejet = fields.Text(
        string='Motif de Rejet',
        tracking=True
    )
    @api.onchange('purchase_order_id')
    def _onchange_purchase_order_id(self):
        for rec in self:
            if rec.purchase_order_id:
                purchase = rec.purchase_order_id 

                # 💰 Met à jour le montant total
                rec.amount_total = purchase.amount_total

                # 🧾 Récupère le fournisseur si PV fournisseur
                if rec.type_pv == 'fournisseur':
                    rec.partner_id_fournisseur = purchase.partner_id.id

                # 📦 Récupère la réception (stock.picking) liée au bon de commande
                picking = self.env['stock.picking'].search([
                    ('purchase_id', '=', purchase.id)
                ], order='id desc', limit=1)

                rec.picking_id = picking.id if picking else False
            else:
                rec.amount_total = 0.0
                rec.partner_id_fournisseur = False
                rec.picking_id = False
        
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
    
    @api.depends('state')
    def _compute_is_locked(self):
        for record in self:
            record.is_locked = record.state in ['valide_achat', 'cloture']
    
    @api.model
    def create(self, vals):
        if vals.get('name', _('Nouveau')) == _('Nouveau'):
            vals['name'] = self.env['ir.sequence'].next_by_code('pv.fournisseur') or _('Nouveau')
        return super(PVFournisseur, self).create(vals)
    
    def _create_validation_line(self, action, user_id, commentaire=''):
        """Crée une ligne de traçabilité de validation"""
        self.env['pv.validation.line'].create({
            'pv_id': self.id,
            'user_id': user_id,
            'action': action,
            'state_from': self.state,
            'commentaire': commentaire,
            'date': fields.Datetime.now()
        })
    
    def action_soumettre(self):
        """Soumettre le PV pour validation"""
        for record in self:
            if record.state != 'brouillon':
                raise UserError(_("Seuls les PV en brouillon peuvent être soumis."))
            
            record.write({'state': 'soumis'})
            record._create_validation_line('soumettre', self.env.user.id)
            
            # Notification au Manager Projets
            record._send_notification('soumis')
        
        return True
    
    def action_valider_manager(self):
        """Validation par le Manager Projets"""
        for record in self:
            if record.state != 'soumis':
                raise UserError(_("Le PV doit être en statut 'Soumis' pour être validé."))
            
            if not self.env.user.has_group('pv_recipe.group_pv_manager'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record.write({
                'state': 'valide_manager',
                'manager_id': self.env.user.id,
                'date_validation_manager': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Manager Projets')
            
            # Notification au Senior Manager
            record._send_notification('valide_manager')
        
        return True
    
    def action_valider_senior(self):
        """Validation par le Senior Manager"""
        for record in self:
            if record.state != 'valide_manager':
                raise UserError(_("Le PV doit être validé par le Manager Projets d'abord."))
            
            if not self.env.user.has_group('pv_recipe.group_pv_senior_manager'):
                raise UserError(_("Vous n'avez pas les droits pour valider ce PV."))
            
            record.write({
                'state': 'valide_senior',
                'senior_manager_id': self.env.user.id,
                'date_validation_senior': fields.Datetime.now()
            })
            record._create_validation_line('valider', self.env.user.id, 'Validation Senior Manager')
            
            # Notification aux Achats
            record._send_notification('valide_senior')
        
        return True
    
    def action_valider_achat(self):
        """Validation finale par les Achats"""
        for record in self:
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
            
            # Déblocage automatique des factures
            record._debloquer_factures()
            
            # Notification à la Comptabilité
            record._send_notification('valide_achat')
        
        return True
    
    def action_rejeter(self):
        """Rejeter le PV"""
        self.ensure_one()
        
        # Vérifier les droits selon l'état actuel
        if self.state == 'soumis' and not self.env.user.has_group('pv_recipe.group_pv_manager'):
            raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
        elif self.state == 'valide_manager' and not self.env.user.has_group('pv_recipe.group_pv_senior_manager'):
            raise UserError(_("Vous n'avez pas les droits pour rejeter ce PV."))
        elif self.state == 'valide_senior' and not self.env.user.has_group('pv_recipe.group_pv_achat'):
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
        
        self.write({
            'state': 'rejete',
            'motif_rejet': motif
        })
        self._create_validation_line('rejeter', self.env.user.id, motif)
        
        # Notification à l'initiateur
        self._send_notification('rejete')
        
        return True
    
    def action_remettre_brouillon(self):
        """Remettre en brouillon (pour l'initiateur après rejet)"""
        for record in self:
            if record.state != 'rejete':
                raise UserError(_("Seuls les PV rejetés peuvent être remis en brouillon."))
            
            if record.initiateur_id != self.env.user:
                raise UserError(_("Seul l'initiateur peut remettre le PV en brouillon."))
            
            record.write({
                'state': 'brouillon',
                'motif_rejet': False
            })
            record._create_validation_line('remettre_brouillon', self.env.user.id)
        
        return True
    
    def action_cloturer(self):
        """Clôturer le PV (automatique après validation Achats)"""
        for record in self:
            if record.state != 'valide_achat':
                raise UserError(_("Le PV doit être validé par les Achats pour être clôturé."))
            
            record.write({'state': 'cloture'})
            record._create_validation_line('cloturer', self.env.user.id, 'Clôture automatique')
        
        return True
    
    def _debloquer_factures(self):
        """Débloquer les factures liées au PV"""
        for record in self:
            for invoice in record.invoice_ids:
                if invoice.state == 'draft':
                    # Logique de déblocage selon votre configuration
                    invoice.message_post(
                        body=_("Facture débloquée suite à la validation du PV %s") % record.name
                    )
    
    def _send_notification(self, state):
        """Envoyer les notifications selon l'état"""
        self.ensure_one()
        
        # Mapping des états vers les groupes à notifier
        notification_map = {
            'soumis': 'pv_recipe.group_pv_manager',
            'valide_manager': 'pv_fournisseur.group_pv_senior_manager',
            'valide_senior': 'pv_fournisseur.group_pv_achat',
            'valide_achat': 'account.group_account_invoice',
            'rejete': False  # Notification à l'initiateur
        }
        
        if state in notification_map:
            if state == 'rejete':
                # Notifier l'initiateur
                self.message_post(
                    body=_("Votre PV a été rejeté. Motif: %s") % self.motif_rejet,
                    partner_ids=[self.initiateur_id.partner_id.id]
                )
            else:
                # Notifier le groupe suivant
                group_xml_id = notification_map[state]
                if group_xml_id:
                    group = self.env.ref(group_xml_id, raise_if_not_found=False)
                    if group:
                        partner_ids = group.users.mapped('partner_id').ids
                        self.message_post(
                            body=_("Un nouveau PV nécessite votre validation: %s") % self.name,
                            partner_ids=partner_ids
                        )