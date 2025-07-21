from odoo import models, fields, api, exceptions


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_validated = fields.Boolean(string='Validated Supplier', default=False, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], default='draft', string='Validation Status', tracking=True)
    active = fields.Boolean(string='Active', default=False)

    def _check_existing_supplier(self):
        existing_partner = self.env['res.partner'].search([
            '|',
            ('dfe', '=', self.dfe),
            ('rccm', '=', self.rccm)
        ], limit=1)
        if existing_partner:
            raise exceptions.ValidationError("A supplier or customer with the same DFE or RCCM already exists.")

    def action_submit(self):
        self.write({'state': 'pending'})
        self._notify_validators()

    def action_approve(self):
        self._check_existing_supplier()
        self.write({'state': 'approved', 'is_validated': True, 'active': True})

    def action_reject(self):
        self.write({'state': 'rejected', 'is_validated': False, 'active': False})

    def _notify_validators(self):
        validators = self.env.ref('supplier_validation.group_supplier_approver').users
        for user in validators:
            self.message_post(body=f"A new supplier {self.name} is pending validation.",
                              partner_ids=[user.partner_id.id])
            mail_values = {
                'subject': 'New Supplier Validation Required',
                'body_html': f'<p>A new supplier <strong>{self.name}</strong> is pending validation.</p>',
                'email_to': user.email,
            }
            self.env['mail.mail'].create(mail_values).send()
            if user.mobile:
                self.env['sms.sms'].create(
                    {'body': f'New supplier {self.name} needs validation.', 'number': user.mobile}).send()

    @api.constrains('is_validated')
    def _restrict_unvalidated_suppliers(self):
        if not self.is_validated:
            raise exceptions.ValidationError("Only validated suppliers can be used in purchases and accounting.")

