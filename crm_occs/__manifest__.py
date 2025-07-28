# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Personnalisation OCCS',
    'version': '0.1',
    'summary': 'Module permettant la personnalisation Odoo pour OCCS',
    'sequence': 1,
    'description':
        """ 
        """,
    'category': 'Customization',
    'author': 'Jean-Jonathan ARRA',
    'license': 'LGPL-3',
    'support': 'jonathan.arra@gmail.com',
    'depends': [
        'base',
        'account',
        'sales_team',
        'sale',
        'purchase',
        'contacts',
        'crm',
        'sale_margin',
        'crm_checklist',
        'workflow_engine'
    ],
    'data': [
        "security/ir_group.xml",
        "security/ir.model.access.csv",
        "data/partner_sequence.xml",
        "views/company_view.xml",
        "views/res_users_views.xml",
        "wizards/res_partner_reject_wizard_view.xml",
        "wizards/sale_order_reject_wizard_view.xml",
        "views/account_move_views.xml",
        "views/res_partner_bank_views.xml",
        "views/res_partner_setting_view.xml",
        "views/sale_view.xml",
        "views/partner_view.xml",
        "views/crm_view.xml"
    ],
    'assets': {
        'web.report_assets_pdf': [
            'crm_occs/static/src/scss/custom_report.scss',
        ]
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}