from odoo import models, fields, _
from odoo.exceptions import ValidationError
import base64

class ImportPNMWizard(models.TransientModel):
    _name = "import.pnm.wizard"
    _description = "Assistant d'importation PNM"

    fichier = fields.Binary("Fichier PNM", required=True)
    nom_fichier = fields.Char("Nom du fichier")

    def importer_fichier(self):
        if not self.nom_fichier or not self.nom_fichier.lower().endswith(".pnm"):
            raise ValidationError(_("Seuls les fichiers avec l'extension '.pnm' sont autorisés."))

        contenu = base64.b64decode(self.fichier).decode("utf-8").splitlines()
        configurations = self.env["pnm.configuration"].search([])

        for ligne in contenu:
            ligne = ligne.rstrip()
            if not ligne or ligne.startswith("OMCI") or len(ligne) < 90:
                continue

            valeurs = {}
            for config in configurations:
                extrait = ligne[config.position_start:config.position_end].strip()
                if config.is_montant:
                    try:
                        extrait = int(extrait.rstrip("N").replace(" ", ""))
                    except Exception:
                        extrait = 0
                valeurs[config.name] = extrait

            self.env["donnee.importee"].create(valeurs)
