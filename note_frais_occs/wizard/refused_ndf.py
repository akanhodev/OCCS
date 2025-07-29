# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class HrExpenseRefuse(models.TransientModel):
    _name = "hr.expense.refuse"
    _description = "Refus note de frais"

    reason = fields.Char(string='Reason', required=True)
    expense_sheet_id = fields.Many2one('hr.expense.sheet')

    @api.model
    def default_get(self, fields):
        res = super(HrExpenseRefuse, self).default_get(fields)
        active_ids = self.env.context.get('active_ids', [])
        res.update({
            'expense_sheet_id': active_ids[0] if active_ids else False,
        })
        return res

    def action_refus_sheet(self):
        self.ensure_one()
        if self.expense_sheet_id:
            self.env['hr.expense.refuse.line'].create({
                'date': fields.Datetime.now(),
                'user_id': self.env.user.id,
                'reason': self.reason,
                'expense_sheet_id': self.expense_sheet_id.id,
            })
            self.expense_sheet_id.write({'reason_refus': True})
            # action_returned = ''
            # if self.env.user.has_group('attachement_prestataire.ing_qualite'):
            #     action_returned = 'returned_to_group_user'
            # if self.env.user.has_group('attachement_prestataire.resp_qualite'):
            #     action_returned = 'returned_to_ing_qualite'
            # if self.env.user.has_group('attachement_prestataire.cont_interne'):
            #     action_returned = 'returned_to_resp_qualite'
            self.expense_sheet_id.action_refus_sheet()

        return {'type': 'ir.actions.act_window_close'}


# class ReturnedRespQualiteWizard(models.TransientModel):
#     _name = "returned.resp_qualite.wizard"
#     _description = "Responsable Qualité retour pour correction"
#
#     reason = fields.Char(string='Reason', required=True)
#     attachement_id = fields.Many2one('sodistra.attachement.prestataire')
#
#     @api.model
#     def default_get(self, fields):
#         res = super(ReturnedRespQualiteWizard, self).default_get(fields)
#         active_ids = self.env.context.get('active_ids', [])
#         res.update({
#             'attachement_id': active_ids[0] if active_ids else False,
#         })
#         return res
#
#     def action_reason_returned(self):
#         self.ensure_one()
#         if self.attachement_id:
#             self.env['retour.attachement.line'].create({
#                 'date': fields.Datetime.now(),
#                 'user_id': self.env.user.id,
#                 'reason': self.reason,
#                 'attachement_id': self.attachement_id.id,
#             })
#             self.attachement_id.write({'reason_returned': True})
#             model = 'returned.resp_qualite.wizard'
#             self.attachement_id.action_returned(model)
#
#         return {'type': 'ir.actions.act_window_close'}
