# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class ConsultationPrix(models.Model):
    _name = 'consultation.prix'
    _description = 'Consultation de Prix'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau')
    )

    date_demande = fields.Date(
        string='Date de demande',
        default=fields.Date.today,
        required=True,
        tracking=True
    )

    demandeur_id = fields.Many2one(
        'res.users',
        string='Demandeur',
        default=lambda self: self.env.user,
        required=True,
        tracking=True
    )

    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumis aux achats'),
        ('in_progress', 'En cours de consultation'),
        ('to_validate', 'À valider'),
        ('validated', 'Validé'),
        ('cancelled', 'Annulé')
    ], string='État', default='draft', tracking=True)

    line_ids = fields.One2many(
        'consultation.prix.line',
        'consultation_id',
        string='Lignes de consultation'
    )

    devis_ids = fields.One2many(
        'consultation.prix.devis',
        'consultation_id',
        string='Devis fournisseurs'
    )

    devis_retenu_id = fields.Many2one(
        'consultation.prix.devis',
        string='Devis retenu'
    )

    justification = fields.Text(
        string='Justification du choix',
        tracking=True
    )

    total_amount = fields.Float(
        string='Montant total',
        compute='_compute_total_amount',
        store=True
    )

    fournisseur_ids = fields.Many2many(
        'res.partner',
        'consultation_prix_fournisseur_rel',
        'consultation_id',
        'partner_id',
        string='Fournisseurs consultés',
        tracking=True
    )

    nombre_fournisseurs = fields.Integer(
        string='Nombre de fournisseurs',
        compute='_compute_nombre_fournisseurs',
        store=True
    )
    nature_id = fields.Many2one("nature.depense", "Type", required=True)
    domaine_id = fields.Many2one('domaine.business', 'Domaine', required=True)
    project_id = fields.Many2one('project.project', string='Projet', required=False)

    @api.depends('fournisseur_ids')
    def _compute_nombre_fournisseurs(self):
        for record in self:
            record.nombre_fournisseurs = len(record.fournisseur_ids)

    @api.constrains('fournisseur_ids')
    def _check_max_fournisseurs(self):
        for record in self:
            if record.state == 'in_progress' and len(record.fournisseur_ids) > 3:
                raise ValidationError(_("Vous ne pouvez pas sélectionner plus de trois fournisseurs."))

    def action_start_consultation(self):
        self.ensure_one()
        if not self.fournisseur_ids:
            raise UserError(_("Veuillez sélectionner au moins un fournisseur avant de démarrer la consultation."))

        # Création automatique des devis pour chaque fournisseur
        for fournisseur in self.fournisseur_ids:
            self.env['consultation.prix.devis'].create({
                'consultation_id': self.id,
                'partner_id': fournisseur.id,
                'currency_id': self.env.company.currency_id.id,
            })

        self.state = 'in_progress'

        # Notification aux acheteurs
        activity_type_id = self.env.ref('mail.mail_activity_data_todo').id
        for fournisseur in self.fournisseur_ids:
            self.activity_schedule(
                'mail.mail_activity_data_todo',
                note=f'Demande de prix à envoyer à {fournisseur.name}',
                user_id=self.env.user.id
            )

    @api.model
    def create(self, vals):
        if vals.get('name', _('Nouveau')) == _('Nouveau'):
            vals['name'] = self.env['ir.sequence'].next_by_code('consultation.prix') or _('Nouveau')
        return super(ConsultationPrix, self).create(vals)

    def action_submit(self):
        self.state = 'submitted'
        # Créer une activité pour l'équipe achats
        self.activity_schedule(
            'mail.mail_activity_data_todo',
            user_id=self.env.ref('purchase.group_purchase_user').users[0].id,
            note=f"Nouvelle consultation de prix à traiter : {self.name}"
        )

    def action_start_consultation(self):
        self.state = 'in_progress'

    def action_mark_to_validate(self):
        self.state = 'to_validate'
        # Créer une activité pour le demandeur
        self.activity_schedule(
            'mail.mail_activity_data_todo',
            user_id=self.demandeur_id.id,
            note=f"Les devis sont disponibles pour validation : {self.name}"
        )

    def action_validate(self):
        if not self.devis_retenu_id:
            raise UserError(_("Veuillez sélectionner un devis à retenir."))
        if not self.justification:
            raise UserError(_("Veuillez justifier votre choix de devis."))
        self.state = 'validated'


class ConsultationPrixLine(models.Model):
    _name = 'consultation.prix.line'
    _description = 'Ligne de consultation de prix'

    consultation_id = fields.Many2one(
        'consultation.prix',
        string='Consultation',
        required=True
    )

    product_id = fields.Many2one(
        'product.product',
        string='Article',
        required=True
    )

    quantity = fields.Float(
        string='Quantité',
        required=True,
        default=1.0
    )

    description = fields.Text(
        string='Description'
    )

    uom_id = fields.Many2one(
        'uom.uom',
        string='Unité de mesure',
        related='product_id.uom_id'
    )


class ConsultationPrixDevis(models.Model):
    _name = 'consultation.prix.devis'
    _description = 'Devis fournisseur'

    name = fields.Char("Référence du Dévis", required=True)

    consultation_id = fields.Many2one(
        'consultation.prix',
        string='Consultation',
        required=True
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Fournisseur',
        required=True,
        domain=[('supplier_rank', '>', 0)]
    )

    amount = fields.Float(
        string='Montant total',
        required=True
    )

    currency_id = fields.Many2one(
        'res.currency',
        string='Devise',
        required=True,
        default=lambda self: self.env.company.currency_id.id
    )

    attachment_ids = fields.Many2many(
        'ir.attachment',
        string='Devis scannés'
    )

    notes = fields.Text(
        string='Notes'
    )