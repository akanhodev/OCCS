from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.requisition'

    type_business = fields.Selection([('interne', 'Interne'), ('externe', "Lié à un projet")], 'Type de facture',
                                     default='interne')
    dossier_id = fields.Many2one('business.case', "Dossier commercial", required=False)
