# Dans un fichier wizard/project_manager_assign_wizard.py
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ProjectManagerAssignWizard(models.TransientModel):
    _name = 'project.manager.assign.wizard'
    _description = 'Assistant d\'affectation de chef de projet'

    project_id = fields.Many2one(
        'project.project',
        string='Projet',
        required=True,
        default=lambda self: self._context.get('active_id')
    )

    user_id = fields.Many2one(
        'res.users',
        string='Chef de projet',
        required=True,
        domain=[('share', '=', False)]  # Uniquement les utilisateurs internes
    )

    start_date = fields.Date(
        string='Date de début',
        default=fields.Date.context_today,
        required=True
    )

    end_date = fields.Date(
        string='Date de fin prévue'
    )

    assignment_date = fields.Date("Date d'affectation", required=False)

    notes = fields.Text(
        string='Notes'
    )

    @api.onchange('user_id')
    def _onchange_user_id(self):
        """Mettre à jour les informations lors du changement de chef de projet"""
        if self.user_id:
            # Vous pouvez ajouter ici une logique pour vérifier la disponibilité
            # ou charger d'autres informations pertinentes
            pass

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        """Validation des dates"""
        for wizard in self:
            if wizard.end_date and wizard.start_date > wizard.end_date:
                raise ValidationError('La date de fin doit être postérieure à la date de début.')

    def action_assign_manager(self):
        """Action d'affectation du chef de projet"""
        self.ensure_one()
        if self.project_id and self.user_id:
            # Mise à jour du projet
            self.project_id.write({
                'user_id': self.user_id.id,
                'date_start': self.start_date,
                'date_end': self.end_date,
                'assignment_date': self.assignment_date,
            })

            # Création d'une activité pour notification
            self.project_id.activity_schedule(
                'mail.mail_activity_data_todo',
                note=f'Affecté comme chef de projet par {self.env.user.name}',
                user_id=self.user_id.id,
                summary='Nouvelle affectation projet'
            )

            # Message dans le chatter du projet
            self.project_id.message_post(
                body=f"""
                    <p>Nouveau chef de projet assigné :</p>
                    <ul>
                        <li>Chef de projet : {self.user_id.name}</li>
                        <li>Date de début : {self.start_date}</li>
                        <li>Date de fin prévue : {self.end_date or 'Non définie'}</li>
                        <li>Notes : {self.notes or ''}</li>
                    </ul>
                """,
                subject="Affectation du chef de projet"
            )

        return {'type': 'ir.actions.act_window_close'}