# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name' : 'Notes de frais OCCS',
    'sequence':1,
    'summary': "Ce module gerer les notes de frais",
    "author": 'Box Africa',
    'category': 'Human Resources/Expenses',
    'description':"Gérer les notes de frais",
    'depends':[
        'base',
        'account',
        'hr_expense',
        'hr',
    ],
    "data":[
        'security/ir.model.access.csv',
        'data/data.xml',
        'data/template_mail.xml',
        'security/user_groups.xml',
        'wizard/refused_ndf.xml',
        'views/hr_expense.xml',
        'views/res_company_view.xml',
        'views/hr_expense_indemnity.xml',
        'views/hr.xml',
    ],
'assets': {
        'web.assets_backend': [
            'note_frais_occs/static/src/views/*.xml',
        ]
    },
    'auto_install': False,
    'application':False,
    'installable': True,
    'license': 'LGPL-3',
}