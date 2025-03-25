from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.ticket'

    service_id = fields.Many2one(
        'helpdesk.service',
        string='Service',
        tracking=True,
    )

    reason_id = fields.Many2one(
        'helpdesk.reason',
        string='Motif',
        tracking=True,
        domain="[('service_id', '=', service_id)]",
    )

    escalation_history_ids = fields.One2many(
        'helpdesk.ticket.escalation',
        'ticket_id',
        string='Historique des escalades',
    )

    escalation_team_id = fields.Many2one(
        'helpdesk.team',
        string='Équipe d\'escalade',
        tracking=True,
    )

    escalation_count = fields.Integer(
        compute='_compute_escalation_count',
        string='Nombre d\'escalades',
    )

    saler_user_id = fields.Many2one(
        'res.users',
        string='Commercial(e)',
        tracking=True,
        default=lambda self: self.env.user.id,
    )

    plaignant = fields.Char(
        string='Nom et prenoms du plaignant',
    )

    plaignant_phone = fields.Char(
        string='Téléphone du plaignant',
    )

    rootcause_id = fields.Many2one('helpdesk.rootcause', string='Cause racine')
    resolution_details = fields.Text('Détails de la résolution',
                                     help="Expliquez comment le ticket a été résolu")
    def action_assign_to_level2(self):
        self.ensure_one()
        if not self.team_id:
            return {
                'warning': {
                    'title': _('Attention'),
                    'message': _('Veuillez d\'abord sélectionner une équipe.')
                }
            }

        # Mise à jour du stage et de l'équipe
        stage_l2 = self.env['helpdesk.stage'].search([
            ('team_ids', 'in', self.team_id.ids),
            ('is_level2', '=', True)  # Vous devez ajouter ce champ dans helpdesk.stage
        ], limit=1)

        if stage_l2:
            self.stage_id = stage_l2.id

        # Obtenir tous les membres de l'équipe
        team_members = self.team_id.member_ids

        # Envoi de la notification
        if team_members:
            template = self.env.ref('helpdesk.mail_template_ticket_level2_assignment')
            for member in team_members:
                template.with_context(team_member=member).send_mail(
                    self.id,
                    force_send=True,
                    email_values={'recipient_ids': [(4, member.partner_id.id)]}
                )

        return True

    def write(self, vals):
        # Si le ticket passe à l'état fermé
        if vals.get('stage_id'):
            new_stage = self.env['helpdesk.stage'].browse(vals['stage_id'])
            if new_stage.is_close:
                for ticket in self:
                    if not ticket.resolution_details:
                        raise ValidationError(
                            "Veuillez renseigner les détails de la résolution avant de clôturer le ticket.")
                    # Envoi de l'email de clôture
                    ticket._send_closure_email()
        return super().write(vals)

    def _send_closure_email(self):
        """Envoie l'email de clôture au plaignant"""
        self.ensure_one()
        template = self.env.ref('helpdesk_occs.email_template_ticket_closed')
        if self.partner_id and self.partner_id.email:
            template.send_mail(self.id, force_send=True)

    @api.onchange('service_id')
    def _onchange_service_id(self):
        self.reason_id = False
        if self.service_id and self.service_id.team_ids:
            self.team_id = self.service_id.team_ids[0]

    @api.onchange('reason_id')
    def _onchange_reason_id(self):
        if self.reason_id:
            self.priority = self.reason_id.priority
            if self.reason_id.team_id:
                self.team_id = self.reason_id.team_id

    def action_escalate_ticket(self):
        return {
            'name': _('Escalader le ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'helpdesk.ticket.escalation.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }

    def _compute_escalation_count(self):
        for ticket in self:
            ticket.escalation_count = len(ticket.escalation_history_ids)
