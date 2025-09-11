# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Business Case',
    'version': '0.1',
    'summary': 'Business Case managenement',
    'sequence': 1,
    'description':
        """ 
        """,
    'category': 'Customization',
    'author': 'Jean-Jonathan ARRA',
    'license': 'LGPL-3',
    'support': 'jarra@box.africa',
    'depends': ['base',
                'account',
                'sale',
                'purchase',
                'contacts',
                'account_disbursement',
                'project_occs',
                'purchase_occs'
            ],
    'data': [
        "security/ir.model.access.csv",
        "data/sequence_data_view.xml",
        #"data/mail_template_data.xml",
        "reports/report_menu_view.xml",
        "views/res_company_view.xml",
        "views/report_dossier_commercial.xml",
        "views/project_project_view.xml",
        "views/saleOrderView.xml",
        "views/purchaseOrderView.xml",
        "views/accountInvoiceView.xml",
        "views/business_case_view.xml",
        "views/purchse_requisition_view.xml",
        #"views/accountDisbrusementView.xml",
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}