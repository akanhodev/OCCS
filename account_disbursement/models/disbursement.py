# models/disbursement.py

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class Disbursement(models.Model):
    _name = 'account.disbursement'
    _description = 'Décaissement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(
        string='Référence',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('Nouveau')
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Bénéficiaire',
        required=True,
        tracking=True
    )

    date = fields.Date(
        string='Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True
    )

    amount = fields.Monetary(
        string='Montant',
        required=True,
        tracking=True
    )

    currency_id = fields.Many2one(
        'res.currency',
        string='Devise',
        required=True,
        default=lambda self: self.env.company.currency_id
    )

    payment_type_id = fields.Many2one(
        'account.disbursement.type',
        string='Type de règlement',
        required=True,
        tracking=True
    )

    journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
        required=True,
        domain=[('type', 'in', ['bank', 'cash'])]
    )

    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumis'),
        ('validated', 'Validé'),
        ('paid', 'Payé'),
        ('cancelled', 'Annulé')
    ], string='État', default='draft', tracking=True)

    company_id = fields.Many2one(
        'res.company',
        string='Société',
        required=True,
        default=lambda self: self.env.company
    )

    note = fields.Text('Notes')

    payment_date = fields.Date('Date de paiement')
    payment_reference = fields.Char('Référence du paiement')

    account_move_id = fields.Many2one(
        'account.move',
        string='Pièce comptable',
        readonly=True,
        copy=False
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('Nouveau')) == _('Nouveau'):
                vals['name'] = self.env['ir.sequence'].next_by_code('account.disbursement') or _('Nouveau')
        return super().create(vals_list)

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_validate(self):
        for record in self:
            if not record.payment_date:
                record.payment_date = fields.Date.today()
            record._create_account_move()
            record.write({'state': 'validated'})

    def action_pay(self):
        self.write({'state': 'paid'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def _create_account_move(self):
        self.ensure_one()
        move_vals = {
            'date': self.payment_date,
            'journal_id': self.journal_id.id,
            'ref': self.name,
            'line_ids': [
                (0, 0, {
                    'name': f"Décaissement - {self.partner_id.name}",
                    'partner_id': self.partner_id.id,
                    'account_id': self.partner_id.property_account_payable_id.id,
                    'debit': 0.0,
                    'credit': self.amount,
                }),
                (0, 0, {
                    'name': f"Décaissement - {self.partner_id.name}",
                    'partner_id': self.partner_id.id,
                    'account_id': self.journal_id.default_account_id.id,
                    'debit': self.amount,
                    'credit': 0.0,
                })
            ]
        }
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        self.account_move_id = move.id