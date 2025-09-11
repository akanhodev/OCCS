#-*- coding:utf-8 -*-


from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError, AccessError



class legalStatus(models.Model):
    _name = "legal.status"
    _description = "Legal Status"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)
    code = fields.Char("Code", required=True)


class ResSegmentation(models.Model):
    _name = "res.segmentation"
    _description = "Segmentation"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)
    code = fields.Char("Code", required=True)


class ResRegimeImposition(models.Model):
    _name = "res.regime.imposition"
    _description = "Regime d'imposition"

    name = fields.Char("Nom", required=True)
    description = fields.Text("Description")
    active = fields.Boolean("Actif", default=True)
    code = fields.Char("Code", required=True)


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
        #for partner in partners:
        #    partner._check_required_attachments()

        return partners

    def _check_required_attachments(self):
        """Vérifier qu'il y a au moins une pièce jointe"""
        self.ensure_one()

        # Exclure les contacts enfants (adresses) - ne vérifier que pour les sociétés/personnes principales
        if self.parent_id:
            return

        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id)
        ])

        if not attachments:
            raise ValidationError(
                _("Au moins une pièce jointe est requise pour le partenaire %(name)s.",
                  name=self.name or _("Nouveau partenaire"))
            )

    # Alternative : Vérification conditionnelle selon le type de partenaire
    def _check_required_attachments_conditional(self):
        """Vérifier les pièces jointes selon des conditions spécifiques"""
        self.ensure_one()

        # Ne vérifier que pour les fournisseurs et les sociétés
        if not (self.is_company or self.supplier_rank > 0):
            return

        # Exclure les contacts enfants
        if self.parent_id:
            return

        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id)
        ])

        if not attachments:
            partner_type = _("fournisseur") if self.supplier_rank > 0 else _("société")
            raise ValidationError(
                _("Au moins une pièce jointe est requise pour ce %(type)s: %(name)s",
                  type=partner_type,
                  name=self.name or _("Nouveau partenaire"))
            )

    # Contrainte Python pour validation lors de changements d'état
    #@api.constrains('state', 'is_company')
    def _check_attachments_on_rank_change(self):
        """Vérifier les pièces jointes quand le partenaire devient fournisseur/client"""
        for partner in self:
            # Vérifier uniquement si devient fournisseur ou société
            if partner.is_company:
                partner._check_required_attachments_conditional()

    # Méthode pour valider les types de documents requis selon le type de partenaire
    def _get_required_document_types(self):
        """Retourne les types de documents requis selon le type de partenaire"""
        self.ensure_one()

        required_docs = []

        if self.is_company:
            required_docs.extend(['siret', 'kbis', 'rib'])

        if self.supplier_rank > 0:
            required_docs.extend(['attestation_fiscale', 'assurance'])

        if self.customer_rank > 0 and self.is_company:
            required_docs.extend(['conditions_generales'])

        return required_docs

    def _validate_required_documents(self):
        """Valide que tous les types de documents requis sont présents"""
        self.ensure_one()

        required_docs = self._get_required_document_types()
        if not required_docs:
            return

        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id)
        ])

        # Vérifier que chaque type requis est présent
        attachment_names = [att.name.lower() for att in attachments if att.name]
        missing_docs = []

        for doc_type in required_docs:
            if not any(doc_type in name for name in attachment_names):
                missing_docs.append(doc_type.replace('_', ' ').title())

        if missing_docs:
            raise ValidationError(
                _("Documents manquants pour %(partner)s: %(docs)s",
                  partner=self.name,
                  docs=', '.join(missing_docs))
            )

    # Méthode utilitaire pour les types de fichiers autorisés
    def _get_allowed_attachment_types(self):
        """Retourne les types de fichiers autorisés pour les partenaires"""
        return ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png', '.xls', '.xlsx']

    def _validate_attachment_type(self, attachment):
        """Valide le type de pièce jointe"""
        allowed_types = self._get_allowed_attachment_types()
        if attachment.name:
            file_ext = '.' + attachment.name.lower().split('.')[-1]
            if file_ext not in allowed_types:
                raise ValidationError(
                    _("Type de fichier non autorisé pour %(partner)s: %(filename)s. "
                      "Types autorisés: %(types)s",
                      partner=self.name,
                      filename=attachment.name,
                      types=', '.join(allowed_types))
                )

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
        #self._validate_required_documents()
        self.state = 'in_prgress'

    def action_confirm_partner(self):
        self.ensure_one()
        self._check_required_attachments_conditional()
        self.state = 'done'
