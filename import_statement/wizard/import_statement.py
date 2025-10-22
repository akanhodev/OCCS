# -*- coding:utf-8 -*-
import re
import os
import csv
from datetime import date
from io import BytesIO, StringIO
import openpyxl
import xlrd
from xlrd import Book

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import base64
import logging

_logger = logging.getLogger(__name__)

mois_abreges = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12
}

class AccountJournal(models.Model):
    _inherit = 'account.journal'

    def action_open_import_wizard(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("import_statement.action_import_oci_statement_import_form_view")
        context = {
            'default_journal_id': self.id,
        }
        action['context'] = context
        action['view_mode'] = 'form'
        action['target'] = 'new'
        return action

class ImportOCIStatement(models.TransientModel):
    _name = "import.oci.statement"
    _description = "Import OCI Statement"

    data_file = fields.Binary("Fichier")
    journal_id = fields.Many2one("account.journal", string="Journal", domain=[('type', '=', 'bank')])
    type_extension = fields.Selection([
        ('xls', 'xls'),
        ('xlsx', 'xlsx'),
        ('csv', 'csv'),
    ], string="Extension fichier")

    def ConversionDate(self, date_string):
        if isinstance(date_string, str):
            jour, mois_txt, annee = date_string.split()
            mois_num = mois_abreges[mois_txt.upper()]
            annee = int(annee)
            if annee < 100:
                annee += 2000  # pour convertir '25' en 2025
            date_obj = date(annee, mois_num, int(jour))
            return date_obj
        return date_string

    def nettoyer_montant(self, valeur):
        """ Nettoie les montants : supprime espaces, remplace virgules par points. """
        return valeur.replace(" ", "").replace(",", ".")

    def get_data(self):
        # Vérifier que le fichier est bien du type sélectionné
        if not self.data_file:
            raise ValidationError(_("Aucun fichier n'a été uploadé."))
        
        # Décoder le fichier pour vérifier son type
        try:
            file_data = base64.b64decode(self.data_file)
        except:
            raise ValidationError(_("Fichier corrompu ou format invalide."))
        
        # Vérification du type de fichier
        if self.type_extension == "xls":
            # Vérifier la signature du fichier XLS
            if not (file_data.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1') or 
                    file_data.startswith(b'\x09\x08\x06\x00\x00\x00\x10\x00')):
                raise ValidationError(_("Le fichier uploadé n'est pas un fichier XLS valide."))
        elif self.type_extension == "xlsx":
            # Vérifier la signature du fichier XLSX (fichier ZIP)
            if not file_data.startswith(b'PK\x03\x04'):
                raise ValidationError(_("Le fichier uploadé n'est pas un fichier XLSX valide."))
        elif self.type_extension == "csv":
            # Vérifier que le fichier peut être décodé en UTF-8 et contient des caractères CSV
            try:
                csv_content = file_data.decode('utf-8')
                # Vérifier la présence de délimiteurs CSV typiques
                if not any(delimiter in csv_content for delimiter in [',', ';', '\t']):
                    raise ValidationError(_("Le fichier uploadé ne semble pas être un fichier CSV valide."))
            except UnicodeDecodeError:
                raise ValidationError(_("Le fichier uploadé n'est pas un fichier CSV valide (encodage incorrect)."))
        if self.journal_id.bank_code == 'BACI':
            if self.type_extension == "xls":
                try:
                    data_file = base64.b64decode(self.data_file)
                    classeur: Book = xlrd.open_workbook(file_contents=data_file)
                except Exception as e:
                    raise ValidationError(_("Erreur lors de l'ouverture du fichier XLS: %s") % str(e))

                for sheet_index in range(classeur.nsheets):
                    sheet = classeur.sheet_by_index(sheet_index)
                    dict_list = []
                    for row_idx in range(sheet.nrows):
                        line = sheet.row_values(row_idx)
                        if line[4]:
                            if line[4] == 'Debit':
                                pass
                            else:
                                # Conversion en objets datetime
                                date_value = self.ConversionDate(line[3])
                                valeur_str = line[4]
                                amount = float(valeur_str.replace(' ', '').replace(',', '.'))
                                d = {
                                    'date': date_value,
                                    'payment_ref': line[2],
                                    'amount': - amount,
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                        if line[5]:
                            if line[5] == 'Credit':
                                pass
                            else:
                                # Conversion en objets datetime
                                date_value = self.ConversionDate(line[3])
                                valeur_str = line[5]
                                amount = float(valeur_str.replace(' ', '').replace(',', '.'))
                                d = {
                                    'date': date_value,
                                    'payment_ref': line[2],
                                    'amount': amount,
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                    if dict_list:
                        print(dict_list)
                        for data in dict_list:
                            self.env['account.bank.statement.line'].create(data)

            if self.type_extension == "xlsx":
                try:
                    classeur = openpyxl.load_workbook(filename=BytesIO(base64.b64decode(self.data_file)), read_only=True)
                except Exception as e:
                    raise ValidationError(_("Erreur lors de l'ouverture du fichier XLSX: %s") % str(e))

                for feuille in classeur.sheetnames:
                    feuille_active = classeur[feuille]
                    dict_list = []
                    for line in feuille_active.iter_rows(min_row=2, max_row=None, min_col=None, max_col=None, values_only=True):
                        if line[4]:
                            if line[4] == 'Debit':
                                pass
                            else:
                                # Conversion en objets datetime
                                date_value = self.ConversionDate(line[3])
                                valeur_str = line[4]
                                amount = float(valeur_str.replace(' ', '').replace(',', '.'))
                                d = {
                                    'date': date_value,
                                    'payment_ref': line[2],
                                    'amount': - amount,
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                        if line[5]:
                            if line[5] == 'Credit':
                                pass
                            else:
                                # Conversion en objets datetime
                                date_value = self.ConversionDate(line[3])
                                valeur_str = line[5]
                                amount = float(valeur_str.replace(' ', '').replace(',', '.'))
                                d = {
                                    'date': date_value,
                                    'payment_ref': line[2],
                                    'amount': amount,
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                    if dict_list:
                        for data in dict_list:
                            self.env['account.bank.statement.line'].create(data)

            if self.type_extension == "csv":
                try:
                    # Décoder le fichier CSV
                    csv_data = base64.b64decode(self.data_file).decode('utf-8')
                    csv_file = StringIO(csv_data)

                    # Lire le CSV avec le délimiteur ';'
                    reader = csv.reader(csv_file, delimiter=';')
                except Exception as e:
                    raise ValidationError(_("Erreur lors de l'ouverture du fichier CSV: %s") % str(e))

                dict_list = []
                pass


        if self.journal_id.bank_code == 'OBA':
            if self.type_extension == "csv":
                try:
                    # Décoder le fichier CSV
                    csv_data = base64.b64decode(self.data_file).decode('utf-8')
                    csv_file = StringIO(csv_data)

                    # Lire le CSV avec le délimiteur ';'
                    reader = csv.reader(csv_file, delimiter=';')
                except Exception as e:
                    raise ValidationError(_("Erreur lors de l'ouverture du fichier CSV: %s") % str(e))

                dict_list = []

                for row in reader:
                    # Ignorer les lignes vides ou les lignes avec moins de 9 colonnes
                    if not row or len(row) < 9:
                        continue

                    # Ignorer les lignes d'en-tête et les lignes de balance
                    if (row[0] and ('Relevé' in row[0] or 'Date comptable' in row[0] or
                                   'Balance at Period' in row[1] or row[0].startswith('Compte') or
                                   row[0].startswith('Client') or row[0].startswith('Devise') or
                                   row[0].startswith('Période') or row[0].startswith('Au'))):
                        continue

                    # Traiter les lignes de données (indices: 0=date, 1=référence, 3=description, 6=débit, 7=crédit)
                    if row[0] and row[1]:  # Si date et référence existent
                        date_value = None
                        try:
                            # Conversion de la date (format: "31-mars-25" ou "28 APR 25")
                            if '-' in row[0]:
                                # Format: "31-mars-25"
                                jour, mois_txt, annee = row[0].split('-')
                                # Convertir le mois français en anglais
                                mois_conversion = {
                                    'janv': 'JAN', 'févr': 'FEB', 'mars': 'MAR', 'avr': 'APR',
                                    'mai': 'MAY', 'juin': 'JUN', 'juil': 'JUL', 'août': 'AUG',
                                    'sept': 'SEP', 'oct': 'OCT', 'nov': 'NOV', 'déc': 'DEC'
                                }
                                mois_txt = mois_conversion.get(mois_txt.lower(), mois_txt.upper())
                                date_string = f"{jour} {mois_txt} {annee}"
                                date_value = self.ConversionDate(date_string)
                            elif ' ' in row[0]:
                                # Format: "28 APR 25" - directement compatible avec ConversionDate
                                date_value = self.ConversionDate(row[0])
                            else:
                                # Autres formats potentiels
                                continue
                        except:
                            continue

                        # Traiter les débits (colonne 6)
                        if row[6] and row[6] != 'Debit' and row[6].strip():
                            try:
                                # Nettoyer et convertir le montant
                                valeur_str = row[6].replace(' ', '').replace(',', '.').replace("'", "")
                                amount = float(valeur_str)
                                description = row[3] if len(row) > 3 and row[3] else ''

                                d = {
                                    'date': date_value,
                                    'payment_ref': description,  # Référence
                                    'amount': -amount,  # Débit = montant négatif
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                            except (ValueError, IndexError):
                                continue

                        # Traiter les crédits (colonne 7)
                        if row[7] and row[7] != 'Crédit' and row[7].strip():
                            try:
                                # Nettoyer et convertir le montant
                                valeur_str = row[7].replace(' ', '').replace(',', '.').replace("'", "")
                                amount = float(valeur_str)

                                d = {
                                    'date': date_value,
                                    'payment_ref': description,  # Référence
                                    'amount': amount,  # Crédit = montant positif
                                    'journal_id': self.journal_id.id,
                                }
                                dict_list.append(d)
                            except (ValueError, IndexError):
                                continue

                # Créer les lignes de relevé bancaire
                if dict_list:
                    for data in dict_list:
                        self.env['account.bank.statement.line'].create(data)    