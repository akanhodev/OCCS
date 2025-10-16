#-*- coding:utf-8 -*-


from odoo import api, fields, models, _, SUPERUSER_ID
from odoo.http import request

from odoo.exceptions import ValidationError, UserError, AccessError

import logging
_logger = logging.getLogger(__name__)


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    project_template_id_ose = fields.Boolean(string="Template de projet OSE", default=False, store=True, compute='_compute_project_template_id_ose')

    @api.onchange('detailed_type', 'service_tracking')
    def _compute_project_template_id_ose(self):
        for rec in self:
            if rec.detailed_type == 'service' and rec.service_tracking == 'project_only':
                company = self.env.company
                project_template = company.project_template_ose_id
                _logger.info(f"Template trouvé: {project_template}")
                if project_template:
                    rec.project_template_id = project_template.id
                    rec.project_template_id_ose = True
            elif rec.detailed_type != 'service':
                rec.project_template_id = False
                rec.project_template_id_ose = False



