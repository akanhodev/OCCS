# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import base64
import collections
import datetime
import hashlib
import pytz
import threading
import time
import math
import re

import requests
from lxml import etree
from werkzeug import urls

from odoo import api, fields, models, tools, SUPERUSER_ID, _
from odoo.modules import get_module_resource
from odoo.osv.expression import get_unaccent_wrapper
from odoo.exceptions import UserError, ValidationError
from odoo.tools import pycompat
from datetime import datetime
from datetime import date
import calendar

from dateutil.relativedelta import relativedelta

import requests
import json


class AccountMove(models.Model):
    _inherit = 'account.move'

    code_journal = fields.Char( string='Code journal',related='journal_id.code',track_visibility='always')
    payment_methode = fields.Selection([
        ('card', 'Carte'),
        ('check', 'Cheque'),
        ('cash', 'Espèce'),
        ('mobile-money', 'Mobile-money'),
        ('transfer', 'Transfert'),
        ('deferred', 'différée'),
    ], string='Méthode paiement', default='', track_visibility="always")
    fne_move_id = fields.Char(string="N° Facture FNE", track_visibility="always")
    fne_token = fields.Char(string="Token", track_visibility="always")
    reference = fields.Char(string="Référence", track_visibility="always")
    date_create = fields.Date(string="Date création")
    fne_create = fields.Boolean(default=False, track_visibility="always")
    fne_avoir_create = fields.Boolean(default=False, track_visibility="always")
    fne_message = fields.Char(string="Etat FNE", default="Facture FNE non créée")
    fne_message2 = fields.Char(string="Etat Avoir FNE", default="Facture Avoir FNE non créée")
    fne_state = fields.Selection([
        ('yes', 'Facture FNE créée'),
        ('no', 'Facture FNE non créée'),
    ], string='Statut FNE', default='no')
    refund_invoice_ids = fields.One2many(
        "account.move", "reversed_entry_id", string="Refund Invoices", readonly=True
    )



    def open_wizard_fne(self):
        if self.id:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'api.wizard',
                'name': 'Générér la facture FNE',
                'view_mode': 'form',
                'context':{
                    'default_move_id':self.id,
                    'default_payment_methode':self.payment_methode,
                    'default_type_client':self.partner_id.type_client,
                    'default_ncc':self.partner_id.ncc,
                    'default_partner_id':self.partner_id.id,
                    'default_partner_phone':self.partner_id.phone,
                    'default_partner_email':self.partner_id.email,
                    'default_url':self.company_id.url,
                    'default_api_key':self.company_id.api_key,
                    'default_pos':self.company_id.pos,
                    'default_user_id':self.user_id.id,

                },
                'target': 'new',
            }


    def action_send_refund_to_api(self):
        for record in self:
            #if wizard.move_id.type != 'out_invoice':
                #continue  # Ne traiter que les factures client

            payload = {
                "items": [],
            }
            for line in record.line_ids:
                if line.quantity != 0 and line.fne_move_line_id:
                    item = {

                        "id": line.fne_move_line_id,  # ID attendu par l'API
                        "quantity": line.quantity,
                        #"id": '24dd93e1-75df-4b14-ad9c-c0d43528a15c',  # ID attendu par l'API
                        #"quantity": 2,
                    }
                    payload['items'].append(item)

            print(payload['items'])
            base_url = f"http://{record.company_id.url}/ws"
            refund_id = record.reversed_entry_id.fne_move_id
            bearer_token = record.company_id.api_key

            url = f"{base_url}/external/invoices/{refund_id}/refund"
            headers = {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'Authorization': f'Bearer {bearer_token}',
                'Cookie': 'NEXT_LOCALE=fr',
            }
            try:
                response = requests.post(url, headers=headers, data=json.dumps(payload))
                print("Status Code:", response.status_code)
                print("Response Body:", response.text)  # <-- très important
                response.raise_for_status()  # bloquant ici si erreur
                #Recuperation de certaines informations dans la reponse de l'api
                result = response.json()

                # Recuperer le token de la facture créé sur la plate-forme de la FNE
                fne_token = result.get("token", {})
                record.fne_token = fne_token
                # Recuperer de la reference de la facture créé sur la plate-forme de la FNE
                reference = result.get("reference", {})
                record.reference = reference
                # Date de création
                record.date_create = fields.Date.today()
                record.fne_create = False
                record.fne_avoir_create = True
                record.fne_message2 = 'Facture Avoir FNE non créée'
                #record.message_post(body="Réponse API : %s" % json.dumps(result, indent=2))
                if response.status_code == 400:
                    result = response.json()
                    error_msg = result.get('message', 'Erreur inconnue')
                    record.message_post(body=f"Erreur API (400) : {error_msg}")
                    raise UserError("Erreur API : Il n'est pas possible de rembourser cette facture")
            except requests.exceptions.RequestException as e:
                record.message_post(body="Erreur lors de l'envoi à l'API : %s" % str(e))
                if response.status_code == 400:
                    result = response.json()
                    error_msg = result.get('message', 'Erreur inconnue')
                    record.message_post(body=f"Erreur API (400) : {error_msg}")
                    raise UserError("Erreur API : Il n'est pas possible de rembourser cette facture")


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    fne_move_line_id = fields.Char(string="Id FNE", track_visibility="always")




class AccountTAX(models.Model):
    _inherit = 'account.tax'

    fne_tva = fields.Selection([
        ('TVA', 'TVA'),
        ('TVAB', 'TVAB'),
        ('TVAC', 'TVAC'),
        ('TVAD', 'TVAD'),
        ('TVAE', 'TVAE'),
    ], string='Fne TVA', default='', track_visibility="always")


