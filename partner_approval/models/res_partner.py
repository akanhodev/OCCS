from odoo import models, fields, api


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_customer = fields.Boolean(string='Est un Client', default=False)
    customer_state = fields.Selection([
        ('draft', 'Brouillon'),
        ('dg_approval', 'Direction Générale'),
        ('client_approval', 'Client'),
        ('dg_approval_2', 'Direction Générale'),
        ('validated', 'Validé'),
        ('rejected', 'Rejeté')
    ], string='État de validation client', default='draft', tracking=True)
    is_supplier = fields.Boolean(string='Est un Fournisseur', default=False)
    supplier_state = fields.Selection([
        ('draft', 'Brouillon'),
        ('sm', 'SM Support'),
        ('do', "Direction des opération"),
        ('validated', 'Validé'),
        ('rejected', 'Rejeté')
    ], string='État de validation fournisseur', default='draft', tracking=True)
    due_diligence = fields.Boolean(string='Demande de due diligence', default=False)

    @api.model
    def create(self, vals):
        """Forcer la validation à la création d'un nouveau client ou fournisseur"""
        partner = super(ResPartner, self).create(vals)
        if partner.is_customer:  # S'assurer que c'est un client
            partner.customer_state = 'draft'
        if partner.is_supplier:  # S'assurer que c'est un fournisseur
            partner.supplier_state = 'draft'
        return partner

    def action_submit_to_dg_customer(self):
        """Soumettre le client à la direction générale"""
        self.ensure_one()
        if self.is_customer:
            self.customer_state = 'dg_approval'

    def action_submit_to_client(self):
        """Soumettre au client"""
        self.ensure_one()
        if self.customer_state == 'dg_approval':
            self.customer_state = 'client_approval'

    def action_submit_to_final_dg_customer(self):
        """Soumettre le client à la direction générale pour validation finale"""
        self.ensure_one()
        if self.customer_state == 'client_approval':
            self.customer_state = 'dg_approval_2'

    def action_do_final_validation(self):
        """Soumettre le client à la direction générale pour validation finale"""
        self.ensure_one()
        if self.customer_state == 'dg_approval_2':
            self.customer_state = 'validated'

    def action_reject_customer(self):
        """Rejeter la demande client"""
        self.ensure_one()
        if self.customer_state in ['dg_approval', 'client_approval']:
            self.customer_state = 'rejected'

    def action_submit_to_sm_support_supplier(self):
        """Soumettre le fournisseur à la direction générale"""
        self.ensure_one()
        if self.is_supplier:
            self.supplier_state = 'sm'

    def action_submit_to_do_supplier(self):
        """Soumettre le fournisseur à la direction générale"""
        self.ensure_one()
        if self.is_supplier:
            self.supplier_state = 'do'

    def action_validate_supplier(self):
        """Valider le fournisseur"""
        self.ensure_one()
        if self.supplier_state == 'do':
            self.supplier_state = 'validated'

    def action_reject_supplier(self):
        """Rejeter la demande fournisseur"""
        self.ensure_one()
        if self.supplier_state == 'do' or self.supplier_state == 'sm':
            self.supplier_state = 'rejected'
