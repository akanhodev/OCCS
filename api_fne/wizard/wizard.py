# -- coding: utf-8 --

from odoo import api, fields, models, _
from odoo.exceptions import RedirectWarning, UserError, ValidationError, AccessError
import requests
import json
import re
import warnings


class ApiWizard(models.TransientModel):
    _name = "api.wizard"
    _description = "Api wizard"



    type_client = fields.Selection([
        ('B2B', 'B2B (Entreprise)'),
        ('B2C', 'B2C (Consommateur final)'),
        ('B2G', 'B2G Etat et Collectivités)'),
        ('B2F', 'B2F (Client international)'),
    ], string='Type client', default='', track_visibility="always")
    ncc = fields.Char(string="NCC", track_visibility="always")
    partner_id = fields.Many2one('res.partner', string='Client',track_visibility='always')
    partner_phone = fields.Char(string="Tel client", track_visibility="always")
    partner_email = fields.Char(string="Email client", track_visibility="always")

    url = fields.Char(string="Url", track_visibility="always")
    api_key = fields.Char(string="Api key", track_visibility="always")
    pos = fields.Char(string="Point of sale", track_visibility="always")
    company_id = fields.Many2one('res.company', string='Société', default=lambda self: self.env.company,track_visibility='always')
    user_id = fields.Many2one('res.users', string='Vendeur', track_visibility='always')

    payment_methode = fields.Selection([
        ('card', 'Carte'),
        ('check', 'Cheque'),
        ('cash', 'Espèce'),
        ('mobile-money', 'Mobile-money'),
        ('transfer', 'Transfert'),
        ('deferred', 'différée'),
    ], string='Méthode paiement', default='', track_visibility="always")
    invoice_type = fields.Char(string="Type facture", track_visibility="always")
    move_id = fields.Many2one('account.move', string='Facture', track_visibility='always')



    def action_send_invoice_to_api(self):
        for wizard in self:
            if wizard.move_id.move_type != 'out_invoice':
                continue  # Ne traiter que les factures client

            payload = {
                "invoiceType": "sale",
                "paymentMethod": wizard.payment_methode,
                "template": wizard.type_client,
                "isRne": False,
                "rne": "",
                "clientNcc": wizard.ncc,
                "clientCompanyName": wizard.partner_id.name,
                "clientPhone": wizard.partner_phone,
                "clientEmail": wizard.partner_email,
                "clientSellerName": wizard.user_id.name,
                "pointOfSale": wizard.pos,
                #"pointOfSale": "Caisse 1",
                "establishment": wizard.company_id.entity,
                "commercialMessage": f"N° Facture Odoo : {wizard.move_id.name}" ,
                "footer": "Toujours la pour votre bonheur",
                "foreignCurrency": "",
                "foreignCurrencyRate": 0,
                "items": [],
                # "customTaxes": [
                #     {
                #         "name": "DTD",
                #         "amount": 5
                #     }
                # ],
                # "discount": 10
            }
            # Construction de la liste des articles (invoice lines)
            ALLOWED_TAXES = {"TVA", "TVAB", "TVAC", "TVAD", "TVAE"}
            for line in wizard.move_id.invoice_line_ids:
                if line.quantity == 0:
                    raise UserError("La quantité sur les lignes de facture doit être supperieur à 0")
                taxes = [tax.fne_tva for tax in line.tax_ids if tax.fne_tva in ALLOWED_TAXES]
                if len(taxes) != 1:
                    raise UserError(
                        f"La ligne '{line.name}' doit avoir exactement une taxe parmi : {', '.join(ALLOWED_TAXES)}")
                item = {
                    "taxes": taxes,
                    #"customTaxes": [],
                    "reference": line.product_id.default_code or '',
                    "description": line.name,
                    "quantity": line.quantity,
                    "amount": line.price_unit,
                    "discount": line.discount or 0.0,
                    "measurementUnit": line.product_uom_id.name
                }
                payload['items'].append(item)

            url = f"http://{wizard.url}/ws/external/invoices/sign"
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f"Bearer {wizard.api_key}"
            }
            try:
                response = requests.post(url, headers=headers, data=json.dumps(payload))
                print("Status Code:", response.status_code)
                print("Response Body:", response.text)  # <-- très important
                response.raise_for_status()  # bloquant ici si erreur
                #Recuperation de certaines informations dans la reponse de l'api
                result = response.json()
                #Recuperer l'Id de la facture créé sur la plate-forme de la FNE
                invoice_id = result.get("invoice", {}).get("id")
                wizard.move_id.fne_move_id = invoice_id
                # Recuperer le token de la facture créé sur la plate-forme de la FNE
                fne_token = result.get("token", {})
                wizard.move_id.fne_token = fne_token
                # Recuperer de la reference de la facture créé sur la plate-forme de la FNE
                reference = result.get("reference", {})
                wizard.move_id.reference = reference
                #Date de création
                wizard.move_id.date_create = fields.Date.today()
                wizard.move_id.fne_create = True
                wizard.move_id.fne_state = 'yes'
                wizard.move_id.fne_message = 'Facture FNE créée'
                wizard.move_id.payment_methode = wizard.payment_methode
                #Recuperation de toutes les lignes de la facture créé pour parcourir
                items = result.get("invoice", {}).get("items", [])
                # Parcours des items et des lignes de facture (attention à l’ordre)
                for line, item in zip(wizard.move_id.invoice_line_ids, items):
                    fne_move_line_id = item.get("id")
                    line.fne_move_line_id = fne_move_line_id
                    print(line.fne_move_line_id)
                wizard.move_id.message_post(body=f"ID de la facture distante : {invoice_id}")
                #wizard.move_id.message_post(body="Réponse API : %s" % json.dumps(result, indent=2))
            except requests.exceptions.RequestException as e:
                wizard.move_id.message_post(body="Erreur lors de l'envoi à l'API : %s" % str(e))

    def action_wizard(self):
        self.action_send_invoice_to_api()
        return


