from odoo import fields, models, api
from odoo.exceptions import ValidationError, UserError, AccessError
import logging
_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def submit_to_validate(self):
        for res in self:
            trash_validations = self.env['res.trash.validation'].search(
                [('res_model', '=', 'sale.order'), ('res_id', '=', self.id)])
            if trash_validations:
                trash_validations.sudo().unlink()
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name), ('res_id', '=', res.id)])
            if attachments:
                if res.type_of_offer == 'ose':
                    res.state = 'sale_approved'
                else:
                    if self.env.user.has_group('sales_team.group_sale_manager'):
                        res.state = 'director_operation'
                    else:
                        res.state = 'senior'

            else:
                raise ValidationError("Les pièces jointes en obligatoires")

    def validate_sale_and_submit(self):
        trash_validations = self.env['res.trash.validation'].search([('res_model', '=', 'sale.order'), ('res_id', '=', self.id)])
        if trash_validations:
            trash_validations.sudo().unlink()
        for res in self:
            attachments = self.env['ir.attachment'].search([('res_model', '=', self._name),
                                                            ('res_id', '=', res.id)])

            if attachments:
                _logger.warning(res.state)
                transition = res.flow_id.get_transition(res.flow_id, res.state)
                if transition:
                    if transition.to_state.is_final:
                        res.action_lock()
                        res.action_confirm()
                    else:
                        self.env['res.trash.validation'].create({
                            'res_model': 'sale.order',
                            'res_id': res.id,
                            'user_initiator_id': res.create_uid.id,
                            'group_validator_ids': [(6, 0, res.stage_id.group_ids.ids)],
                            'date_submit': fields.Datetime.now(),
                        })
                    res.state = transition.to_state.code
                    res.final_state =  transition.to_state.is_final
                    if transition:
                        for template in transition.mail_template_ids:
                            res._manage_notification(template)
                else:
                    raise ValidationError("Aucune transition disponible")
            else:
                raise ValidationError("Les pièces jointes sont obligatoires")

