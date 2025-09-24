# -*- coding:utf-8 -*-

import datetime

from odoo import models, _


class RapportsDgpeBudget(models.AbstractModel):
    _name = 'report.project_occs.suivi_projet_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    i = 0

    # Formattage pour les headers
    h_format = {
        'bold': 1,
        'border': 1,
        'font_size': 8,
        'align': 'center',
        'valign': 'vcenter',
        'fg_color': '#009933',
        'text_wrap': 1,
    }
    h_format2 = {
        'bold': 1,
        'border': 1,
        'font_size': 8,
        'align': 'left',
        'valign': 'vcenter',
        'fg_color': 'gray',
        'text_wrap': 1
    }

    c_format = {
        'bold': 0,
        'border': 1,
        'align': 'left',
        'font_size': 8,
        'valign': 'vcenter',
        'fg_color': 'white',
    }
    c_format2 = {
        'bold': 0,
        'border': 1,
        'align': 'right',
        'font_size': 8,
        'valign': 'vcenter',
        'fg_color': 'white',
    }
    d_format = {
        'bold': 0,
        'border': 1,
        'align': 'center',
        'valign': 'vcenter',
        'fg_color': 'white',
        'num_format': 'dd/mm/yy',
    }

    a_format = {
        'border': 1,
        'align': 'right',
        'valign': 'vcenter',
        'num_format': '#,##0'
    }

    a_total_format = {
        'border': 1,
        'align': 'right',
        'valign': 'vcenter',
        'num_format': '#,##0',
        'fg_color': 'gray',
    }

    def formatSheet(self, sheet):
        sheet.set_column('A:A', 40)
        sheet.set_column('B:ZZ', 15)

    def generate_xlsx_report(self, workbook, data, objs):
        for obj in objs:
            print(data)
            print('here')
            self.env.context.get('data')
            sheet = workbook.add_worksheet("Suivi des Projets")
            sheet.set_column(1, 100, 25)
            ids = obj.id
            workbook.add_format({'bold': True})
            header_format = workbook.add_format(self.h_format)
            header_format2 = workbook.add_format(self.h_format2)
            content_format = workbook.add_format(self.c_format)
            content_format2 = workbook.add_format(self.c_format2)
            date_format = workbook.add_format(self.d_format)
            amount_format = workbook.add_format(self.a_format)
            amount_total_format = workbook.add_format(self.a_total_format)
            docs = self.env['suivi.projet.wizard'].browse(ids)
            self.formatSheet(sheet)
            sheet.write("A1", "REF", header_format) # 0
            sheet.write("B1", "DATE RECEP", header_format) # 1
            sheet.write("C1", "FIN PREV", header_format) # 2
            sheet.write("D1", "STATUT", header_format) # 3
            sheet.write("E1", "Taux AVANCEMENT", header_format) # 4
            sheet.write("F1", "DATE PV", header_format) # 5
            sheet.write("G1", "CLIENT", header_format) # 6
            sheet.write("H1", "INTITULE DU PROJET", header_format) # 7
            sheet.write("I1", "PROJET A RISQUE", header_format) # 8
            sheet.write("J1", "TYPE", header_format) # 9
            sheet.write("K1", "SECTEUR", header_format) # 10
            sheet.write("L1", "COMMERCIAL", header_format) # 11
            sheet.write("M1", "CHEF DE PROJET", header_format) # 12
            sheet.write("N1", "CA HT", header_format) # 13
            sheet.write("O1", "NOMS DE PRESTATAIRES", header_format) # 14
            sheet.write("P1", "CHARGE HT", header_format) # 15
            sheet.write("Q1", "PRÉSENCE D'UN CONTRAT DE MAINTENANCE", header_format) # 16
            sheet.write("R1", "PÉRIODICITÉ DU RENOUVELLEMENT DE MAINTENANCE", header_format) # 17
            sheet.write("S1", "DATE DE DEBUT DU CONTRAT DE MAINTENANCE", header_format) # 18
            sheet.write("T1", "DATE DE FIN DU CONTRAT DE MAINTENANCE", header_format) # 19
            sheet.write("U1", "PRÉSENCE D'UNE LICENCE", header_format) # 20
            sheet.write("V1", "PÉRIODICITÉ DU RENOUVELLEMENT DE LICENCE", header_format) # 21
            sheet.write("W1", "DATE DE DEBUT DU CONTRAT DE LICENCE", header_format) # 22
            sheet.write("X1", "DATE DE FIN DU CONTRAT DE LICENCE", header_format) # 23
            sheet.write("Y1", "EBITDA", header_format) # 24
            suivi_projet_data = data['suivi_projet_data']
            i = 1
            for projet_data in suivi_projet_data:
                sheet.write(i, 0, projet_data['reference'], content_format2)
                sheet.write(i, 1, projet_data['date_recep'], content_format2)
                sheet.write(i, 2, projet_data['fin_prev'], content_format2)
                sheet.write(i, 3, projet_data['statut'], content_format2)
                sheet.write(i, 4, projet_data['taux_avancement'], content_format2)
                sheet.write(i, 5, projet_data['date_pv'], content_format2)
                sheet.write(i, 6, projet_data['partner_id'], content_format2)
                sheet.write(i, 7, projet_data['name'], content_format2)
                sheet.write(i, 8, projet_data['projet_risque'], content_format2)
                sheet.write(i, 9, projet_data['domaine'], content_format2)
                sheet.write(i, 10, projet_data['secteur'], content_format2)
                sheet.write(i, 11, projet_data['commercial'], content_format2)
                sheet.write(i, 12, projet_data['chef_projet'], content_format2)
                sheet.write(i, 13, projet_data['ca_sale'], content_format2)
                sheet.write(i, 14, projet_data['prestataires'], content_format2)
                sheet.write(i, 15, projet_data['service_charge'], content_format2)
                sheet.write(i, 16, projet_data['contrat_maintenance'], content_format2)
                sheet.write(i, 17, projet_data['renouvellement'], content_format2)
                sheet.write(i, 18, projet_data['date_debut_contrat_maintenance'], content_format2)
                sheet.write(i, 19, projet_data['date_fin_contrat_maintenance'], content_format2)
                sheet.write(i, 20, projet_data['licence'], content_format2)
                sheet.write(i, 21, projet_data['renouvellement_licence'], content_format2)
                sheet.write(i, 22, projet_data['date_debut_contrat_licence'], content_format2)
                sheet.write(i, 23, projet_data['date_fin_contrat_licence'], content_format2)
                sheet.write(i, 24, projet_data['sale_margin'], content_format2)
                i += 1
            # sheet.write(k, 0, 'Total', header_format2)
            # sheet.write(k, 1, cmu_employe, content_format2)
            # sheet.write(k, 2, cmu_employeur, content_format2)
