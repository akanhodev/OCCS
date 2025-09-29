from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import date
import logging
_logger = logging.getLogger(__name__)



class SAVContract(models.Model):
    _name = 'sav.contract'
    _description = 'Contrat de Service Après-Vente'
    _rec_name = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Numéro du contrat', required=True, copy=False, default='Nouveau')
    display_name = fields.Char(string='Nom', compute='_compute_display_name', store=True)
    saler_user_id = fields.Many2one(
        'res.users',
        string='Commercial(e)',
        tracking=True,
        #default=lambda self: self.env.user.id,
    )
    partner_id = fields.Many2one('res.partner', string='Client', tracking=True)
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
    domaine_business_id = fields.Many2one('domaine.business', string="Domaine d'activité")
    ref_telco = fields.Char(string="Référence Telco")
    address_id = fields.Many2one("res.partner", string="Adresse",
                                 domain="[('parent_id', '=', partner_id)]",
                                 help="Adresse de facturation du client pour ce ticket")
    address_site = fields.Char("Localisation")
    contact_site = fields.Char("Nom et Prénom")
    phone_site = fields.Char("Téléphone")
    email_site = fields.Char("Email")


    """def name_get(self):
        return [(rec.id, f"{rec.name} - {rec.partner_id.name}") for rec in self]"""

    """def name_get(self):
        result = []
        for rec in self:
            display_name = f"{rec.name} - {rec.partner_id.name}" if rec.partner_id else rec.name
            result.append((rec.id, display_name))
        return result"""

    # @api.depends("state", "name", "partner_id")
    # def _compute_display_name(self):
    #     for rec in self:
    #         etat_label = dict(rec._fields['state'].selection).get(rec.state)
    #         #rec.display_name = f"{rec.partner_id.name} - {rec.name} - {str(etat_label).upper()}"
    #         rec.display_name = f"{rec.name} - {rec.partner_id.name}"

    def _generate_contract_number(self):
        sequence =  self.env['ir.sequence'].next_by_code('sav.contract')
        code = self.domaine_business_id.code
        _logger.info('hhhhhhhhhhhhhhhhhhhhhhhh %s', self.domaine_business_id.code)
        name = code + sequence[3:5] + sequence[6:]
        _logger.info('hhhhhhhhhhhhhhhhhhhhhhhh %s', name)
        return name

    @api.model
    def create(self, vals):
        if vals.get('name', 'Nouveau') == 'Nouveau':
            sequence = self.env['ir.sequence'].next_by_code('sav.contract')
            domaine_business_id = self.env['domaine.business'].search([('id', '=', vals.get('domaine_business_id'))],
                                                                      limit=1)
            #name = domaine_business_id.code + sequence
            name = domaine_business_id.code + sequence[3:5] + sequence[6:]
            vals['name'] = name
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

    """def name_get(self):
        return [(rec.id, f"{rec.name} - {rec.partner_id.name}") for rec in self]"""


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
    ref_telco = fields.Char(related="contract_id.ref_telco", string="Référence Telco", store=True)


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

    @api.depends('is_company', 'name', 'parent_id.name', 'type', 'company_name', 'commercial_company_name')
    def _compute_complete_name(self):
        displayed_types = self._complete_name_displayed_types
        # determine the labels of partner types to be included
        # as 'displayed_types' (without user lang to avoid context dependency)
        type_description = dict(self._fields['type']._description_selection(self.with_context({}).env))
        for partner in self:
            name = partner.name or ''
            if partner.company_name or partner.parent_id:
                if not name and partner.type in displayed_types:
                    name = type_description[partner.type]
                if not partner.is_company:
                    #name = f"{partner.commercial_company_name or partner.sudo().parent_id.name}, {name}"
                    name = name

            partner.complete_name = name
