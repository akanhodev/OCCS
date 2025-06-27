# -*- coding:utf-8 -*-
import re

import os

from datetime import date
from io import BytesIO, StringIO
import openpyxl
import xlrd
from xlrd import Book

from odoo import api, fields, models, _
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

    def get_data(self):
        if self.type_extension == "xls":
            data_file = base64.b64decode(self.data_file)
            classeur: Book = xlrd.open_workbook(file_contents=data_file)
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
            classeur = openpyxl.load_workbook(filename=BytesIO(base64.b64decode(self.data_file)), read_only=True)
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
