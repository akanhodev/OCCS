# -- coding: utf-8 --
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Api FNE',
    'version': '16.0',
    'sequence': 1,
    'autor': 'KHALIF CISSE +225 0160312899',
    'description': """
    Integration de l'Api pour la génération des factures normalisées électronique ...
    ====================
    """,
    'category': 'documents,projet',
    'website': 'www.box.africa',
    'images': [''],
    'depends': ['base_setup', 'base','portal','account'],
    'data': [
        'security/group_security.xml',
        'security/ir.model.access.csv',
        'wizard/wizard.xml',
        'views/account_move_view.xml',
        'views/account_invoice_view.xml',
        'views/fne_tva_view.xml',
        'views/company_view.xml',
        'views/partner_view.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}