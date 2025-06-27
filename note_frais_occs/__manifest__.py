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
        'account',
        'hr_expense',
    ],
    "data":[
        #'security/ir.model.access.csv',
        'security/user_groups.xml',
        'views/hr_expense.xml',
        'views/res_company_view.xml',
    ],
    'auto_install': False,
    'application':False,
    'installable': True,
    'license': 'LGPL-3',
}