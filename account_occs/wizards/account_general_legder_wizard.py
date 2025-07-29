from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import logging
_logger = logging.getLogger(__name__)


class AccountGeneralLedgerWizard(models.TransientModel):
    _name = 'account.general.ledger.wizard'
    _description = 'Assistant Grand Livre'

    date_from = fields.Date('Date début', required=True)
    date_to = fields.Date('Date fin', required=True)
    company_id = fields.Many2one(
        'res.company',
        string='Société',
        required=True,
        default=lambda self: self.env.company
    )
    account_ids = fields.Many2many(
        'account.account',
        string='Comptes',
        required=True
    )
    include_initial_balance = fields.Boolean(
        'Inclure solde initial',
        default=True
    )
    export_format = fields.Selection([
        ('pdf', 'PDF'),
        ('xlsx', 'Excel')
    ], string='Format d\'export', default='xlsx', required=True)

    def action_generate(self):
        self.ensure_one()
        report = self.env['account.general.ledger.custom'].create({
            'name': f'Grand Livre {self.date_from} - {self.date_to}',
            'date_from': self.date_from,
            'date_to': self.date_to,
            'company_id': self.company_id.id,
            'account_ids': [(6, 0, self.account_ids.ids)],
            'include_initial_balance': self.include_initial_balance
        })

        if self.export_format == 'xlsx':
            return self._export_xlsx(report)
        return self._export_pdf(report)