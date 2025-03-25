#coding: utf-8

from odoo import _, fields, models
from odoo.exceptions import AccessError
from ..models.crm_lead import SuperRightsCheck


ACESSERRORMESSAGE = _(u"Désolé, mais vous n'avez pas le droit de confirmer/désapprouver '{0}'! \
Veuillez contacter votre administrateur système pour obtenir de l'aide.")


class crm_check_list(models.Model):
    """
    The model to keep check list items
    """
    _name = "crm.check.list"
    _description = "Check List"

    name = fields.Char(string="Que faut-il faire à ce stade ?", required=True)
    description = fields.Text(string="Notes")
    crm_stage_st_id = fields.Many2one("crm.stage", string="Étape CRM", required=True)
    team_ids = fields.Many2many(
        "crm.team",
        "crm_team_crm_check_list_rel_table",
        "crm_team_id",
        "crm_check_list_id",
        string="Uniquement pour les équipes",
        help="S'il n'est pas défini, ce point de contrôle sera appliqué aux opportunités pour toutes les équipes",
    )
    group_ids = fields.Many2many(
        "res.groups",
        "res_groups_crm_check_list_rel_table",
        "res_groups_id",
        "crm_check_list_id",
        string="Groupes d'utilisateurs",
        help="Seuls les utilisateurs de ces groupes pourront approuver ce point de contrôle. Laissez ce champ vide si \
         n'importe quel utilisateur peut confirmer cet élément",
    )
    should_be_reset = fields.Boolean(
        string="Non enregistré",
        help="Si cette case est cochée à chaque fois qu'une opportunité est réinitialisée à cette étape, \
        ce point de contrôle doit être confirmé, qu'il ait été confirmé auparavant ou non.",
    )
    sequence = fields.Integer(string="Sequence")

    _order = "sequence, id"

    @SuperRightsCheck
    def action_check_cheklist_rights(self):
        """
        The method to check rights to fill check list item
        """
        for item in self:
            if item.group_ids and not (self.env.user.groups_id & item.group_ids):
                raise AccessError(ACESSERRORMESSAGE.format(item.name))
        return True

    def _get_filtered(self, stage_id, team_id):
        """
        The method to make sure checkpoint relates to the exact stage and team

        Args:
         * stage_id - crm.stage object
         * team_id - crm.team object

        Returns:
         * crm.check.list recordset
        """
        final_checkpoint_ids = self.env["crm.check.list"]
        if self:
            for item in self:
                if item.crm_stage_st_id == stage_id:
                    if not item.sudo().team_ids:
                        final_checkpoint_ids += item
                    elif team_id and team_id.id in item.sudo().team_ids.ids:
                        final_checkpoint_ids += item
        return final_checkpoint_ids
