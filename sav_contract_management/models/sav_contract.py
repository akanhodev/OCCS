from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import date


class SAVContract(models.Model):
    _name = 'sav.contract'
    _description = 'Contrat de Service Après-Vente'
    _rec_name = 'display_name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Numéro du contrat', required=True, copy=False, default='Nouveau')
    display_name = fields.Char(string='Nom', compute='_compute_display_name', store=True)
    saler_user_id = fields.Many2one(
        'res.users',
        string='Commercial(e)',
        tracking=True,
        default=lambda self: self.env.user.id,
    )
    partner_id = fields.Many2one('res.partner', string='Client', required=True, tracking=True)
    start_date = fields.Date(string='Date de début', required=True, tracking=True)
    end_date = fields.Date(string='Date de fin', required=True, tracking=True)
    duration = fields.Integer(string="Durée (jours)", compute="_compute_duration", store=True)
    contract_type = fields.Selection([
        ('standard', 'Standard'),
        ('premium', 'Premium'),
        ('autre', 'Autre')
    ], string='Type de contrat', default='standard', required=True, tracking=True)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('active', 'Actif'),
        ('expired', 'Expiré'),
        ('cancelled', 'Résilié')
    ], string="État", default='draft', tracking=True)
    line_ids = fields.One2many('sav.contract.line', 'contract_id', string='Produits et Services')
    terms = fields.Text(string="Conditions contractuelles")
    company_id = fields.Many2one("res.company", "Société", default=lambda self: self.env.company.id)


    """def name_get(self):
        return [(rec.id, f"{rec.name} - {rec.partner_id.name}") for rec in self]"""

    def name_get(self):
        result = []
        for rec in self:
            display_name = f"{rec.name} - {rec.partner_id.name}" if rec.partner_id else rec.name
            result.append((rec.id, display_name))
        return result

    @api.depends("state", "name", "partner_id")
    def _compute_display_name(self):
        for rec in self:
            etat_label = dict(rec._fields['state'].selection).get(rec.state)
            #rec.display_name = f"{rec.partner_id.name} - {rec.name} - {str(etat_label).upper()}"
            rec.display_name = f"{rec.name} - {rec.partner_id.name}"

    def _generate_contract_number(self):
        return self.env['ir.sequence'].next_by_code('sav.contract')

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nouveau') == 'Nouveau':
            vals['name'] = self._generate_contract_number()
        return super().create(vals)

    @api.depends('start_date', 'end_date')
    def _compute_duration(self):
        for rec in self:
            if rec.start_date and rec.end_date:
                rec.duration = (rec.end_date - rec.start_date).days
            else:
                rec.duration = 0

    def action_activate(self):
        for contract in self:
            if contract.state == 'draft':
                contract.state = 'active'

    def action_expire(self):
        for contract in self:
            contract.state = 'expired'

    def action_cancel(self):
        for contract in self:
            contract.state = 'cancelled'

    def name_get(self):
        return [(rec.id, f"{rec.name} - {rec.partner_id.name}") for rec in self]


class SAVContractLine(models.Model):
    _name = 'sav.contract.line'
    _description = 'Ligne de contrat SAV'
    _rec_name = 'display_name'

    contract_id = fields.Many2one('sav.contract', string='Contrat', ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Produit/Service', required=True)
    quantity = fields.Float(string='Quantité', default=1.0)
    display_name = fields.Char(string='Nom', compute='_compute_display_name', store=True)
    serial_number = fields.Char("Numéro de série/Ref Abonnement", required=True)
    start_date = fields.Date(string='Date de début', required=True, tracking=True)
    end_date = fields.Date(string='Date de fin', required=True, tracking=True)
    duration = fields.Integer(string="Durée (jours)", compute="_compute_duration", store=True)
    state = fields.Selection([
        ('active', 'Actif'),
        ('expired', 'Expiré'),
        ('cancelled', 'Résilié')
    ], string="État", default='active', tracking=True)


    @api.depends("contract_id", "product_id", "serial_number")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.contract_id.name} - {rec.product_id.name} - {rec.serial_number}"

    @api.depends('start_date', 'end_date')
    def _compute_duration(self):
        for rec in self:
            if rec.start_date and rec.end_date:
                rec.duration = (rec.end_date - rec.start_date).days
            else:
                rec.duration = 0

class ResPartner(models.Model):
    _inherit = 'res.partner'
