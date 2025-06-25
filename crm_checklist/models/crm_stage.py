#coding: utf-8

from odoo import fields, models


class crm_stage(models.Model):
    """
    Overwrite to add checklist and checklist settings
    """
    _inherit = "crm.stage"

    default_crm_check_list_ids = fields.One2many("crm.check.list", "crm_stage_st_id", string="Checklist")
    no_need_for_checklist = fields.Boolean(
        string="Pas besoin de liste de contrôle",
        help="Si cette case est cochée, lorsque vous déplacez un dossier à cette étape, aucune liste de contrôle n'est requise (par exemple pour « Annulé »)"
    )
    cannot_be_missed = fields.Boolean(
        string="Interdire de sauter cette étape",
        help="Si cette case est cochée, cette étape ne peut pas être ignorée si un dossier est déplacé plus loin. "
    )
    forbid_back_progress = fields.Boolean(
        string="Interdire la régression à ce stade",
        help="Si cette case est cochée, il sera impossible de déplacer un dossier de cette étape vers les étapes ultérieures.",
    )
