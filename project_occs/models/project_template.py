#-*- coding:utf-8 -*-

import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)


class ProjectTaskTemplate(models.Model):
    _name = "project.project.task_template"
    _description = "Project Task Template"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description", required=False)
    template_task_list_ids = fields.One2many("project.template.task.check_list", "template_task_id", "Check List",
                                             required=False)
    stage_id = fields.Many2one("project.project.stage", "Etage", required=True)


class projectTemplateTaskCheck_list(models.Model):
    """
    The model to keep check list items for the project's tasks
    """
    _name = "project.template.task.check_list"
    _description = "Check List for Project Template's Tasks"

    name = fields.Char(string="Que faut-il faire à ce stade ?", required=True)
    description = fields.Text(string="Notes")
    template_task_id = fields.Many2one("project.project.task_template", string="Étape CRM", required=True)
    should_be_reset = fields.Boolean(
        string="Non enregistré",
        help="Si cette case est cochée à chaque fois qu'une opportunité est réinitialisée à cette étape, \
        ce point de contrôle doit être confirmé, qu'il ait été confirmé auparavant ou non.",
    )
    sequence = fields.Integer(string="Sequence")

    _order = "sequence, id"
