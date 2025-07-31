# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name' : 'Import OCI statement',
    'sequence':1,
    'summary': "Ce module permet d'import les relevets",
    "author": 'Box Africa',
    'category': 'Accounting/Accounting',
    'description':"Impoter les relevés bancaire",
    'depends':[
        'account',
        'account_accountant',
    ],
    "data":[
        'security/ir.model.access.csv',
        'wizard/import_statement.xml',
        'views/extendJournalViews.xml',
    ],
    'auto_install': False,
    'application':False,
    'installable': True,
    'license': 'LGPL-3',
    'pre_init_hook': 'pre_init_hook',
}