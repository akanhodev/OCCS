from odoo import models, fields

class DonneeImportee(models.Model):
    _name = "donnee.importee"
    _description = "Donnée importée depuis fichier PNM"

    operation = fields.Char("Opération")
    centre_cout = fields.Char("Centre de coût")
    journal = fields.Char("Journal")
    libelle = fields.Char("Libellé")
    sens = fields.Char("Sens")
    montant = fields.Float("Montant")
