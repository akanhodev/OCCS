from lxml import etree

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)


class HelpdeskTeam(models.Model):
    _inherit = 'helpdesk.team'

    domaine_id = fields.Many2one("domaine.business", "Domaine")
    email = fields.Char("Email de diffusion")





