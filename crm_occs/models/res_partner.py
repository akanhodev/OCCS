#-*- coding:utf-8 -*-


from odoo import api, fields, models



class legalStatus(models.Model):
    _name = "legal.status"
    _description = "Legal Status"

    name = fields.Char("Nom", required=True)
    code = fields.Char("Code", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResSegmentation(models.Model):
    _name = "res.segmentation"
    _description = "Segmentation"

    name = fields.Char("Nom", required=True)
    code = fields.Char("Code", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResRegimeImposition(models.Model):
    _name = "res.regime.imposition"
    _description = "Regime d'imposition"

    name = fields.Char("Nom", required=True)
    code = fields.Char("Code", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)


class ResPartner(models.Model):
    _inherit = 'res.partner'

    legal_status_id = fields.Many2one("legal.status", "Forme juridique", required=False)
    segmentation_id = fields.Many2one("res.segmentation", "Segmentation", required=False)
    numero_rc = fields.Char("Registre de commerce", required=False)
    deposit_required = fields.Boolean("Acompte obligatoire", default=True)
    capital_social = fields.Float("Capital Social", required=True)
    regime_imposition_id = fields.Many2one("res.regime.imposition", "Regime d'imposition", required=False)
    state = fields.Selection([('draft', "Brouillon"),('in_prgress', 'En cours de validation'),
                              ('done', 'Validé'), ('rejected', 'Rejeté')], default='draft', string="Etat")
    rejection_reason = fields.Text('Motif du rejet', required=False)
    date_reject = fields.Datetime("Date de rejet")
    rejected_by = fields.Many2one("res.users", "Rejeté par")

    @api.model
    def default_get(self, fields_list):
        vals = super().default_get(fields_list)
        reference = self.env['ir.sequence'].next_by_code('res.partner.seq')
        vals['company_registry'] = reference
        vals['ref'] = reference
        return vals

    _sql_constraints = [('name_unique', 'unique(company_type, vat, numero_rc, company_id)', 'Le Compte contribuale et Registre de commerce doivent être uniques.')]

    @api.model_create_multi
    def create(self, vals_list):
        """Surcharge create avec validation des pièces jointes"""
        # Créer les enregistrements
        partners = super().create(vals_list)

        # Vérifier les pièces jointes pour chaque partenaire créé
        # for partner in partners:
        #    partner._check_required_attachments()

        return partners

    def _check_required_attachments(self):
        """Vérifier qu'il y a au moins une pièce jointe"""
        self.ensure_one()

        # Exclure les contacts enfants (adresses) - ne vérifier que pour les sociétés/personnes principales
        if self.parent_id:
            return

    # Override write pour vérifier lors des modifications
    def write(self, vals):
        """Surcharge write pour valider lors des modifications importantes"""
        result = super().write(vals)

        # Si modification du rang fournisseur/client ou du type société
        #        if any(field in vals for field in ['supplier_rank', 'customer_rank', 'is_company']):
        #            for partner in self:
        #                partner._check_required_attachments_conditional()

        return result

    def action_submit_to_confirm(self):
        self.ensure_one()
        self._check_required_attachments_conditional()
        # self._validate_required_documents()
        self.state = 'in_prgress'

    def action_confirm_partner(self):
        self.ensure_one()
        self._check_required_attachments_conditional()
        self.state = 'done'



