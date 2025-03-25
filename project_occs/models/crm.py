from odoo import fields, models, api

import logging
_logger = logging.getLogger(__name__)

class CRMLead(models.Model):
    _inherit = 'crm.lead'


    def action_set_won(self):
        """ Won semantic: probability = 100 (active untouched) """
        result = super(CRMLead, self).action_set_won()
        _logger.warning("ok cool le test")
        return result

    def action_set_won_rainbowman(self):
        result = super(CRMLead, self).action_set_won_rainbowman()
        _logger.warning("Juste un test")
        return True
