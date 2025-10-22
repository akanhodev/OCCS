from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


import logging
_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = 'res.company'

    code_entity = fields.Char("Code Entité", required=True, default="0095")
