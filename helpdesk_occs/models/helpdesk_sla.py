from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError

import logging
_logger = logging.getLogger(__name__)


class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.sla'

    domaine_id = fields.Many2one("domaine.business", "Domaine", required=False)
    motif_id = fields.Many2one("helpdesk.reason", "Sous Motif", required=False, tracking=True,
                               domain="[('team_id', '=', team_id)]")