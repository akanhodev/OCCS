# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PVRejectWizard(models.TransientModel):
    _name = 'pv.reject.wizard'
    _description = 'Wizard de Rejet PV'

    pv_recipe_id = fields.Many2one(
        'pv.recipe',
        string='PV',
        required=True,
        readonly=True
    )
    
    motif_rejet = fields.Text(
        string='Motif de Rejet',
        required=True
    )
    
    def action_confirm_reject(self):
        """Confirmer le rejet"""
        self.ensure_one()
        
        if not self.motif_rejet:
            raise ValidationError(_("Le motif de rejet est obligatoire."))
        if self.pv_recipe_id.type_pv == "fournisseur":
            self.pv_recipe_id.write({
                'state': 'rejete',
                'motif_rejet': self.motif_rejet
            })
        else:
            self.pv_recipe_id.write({
                'state_client': 'rejete',
                'motif_rejet': self.motif_rejet
            })
        
        self.pv_recipe_id._create_validation_line('rejeter', self.env.user.id, self.motif_rejet)
        self.pv_recipe_id._send_rejection_notification(self.motif_rejet)
        
        return {'type': 'ir.actions.act_window_close'}
    
    def action_cancel(self):
        """Annuler le rejet"""
        return {'type': 'ir.actions.act_window_close'}