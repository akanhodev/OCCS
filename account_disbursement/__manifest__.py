# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name' : 'Account disbursement',
    'version' : '1.1',
    'summary': 'Account',
    'sequence': 15,
    'description': """
    """,
    'license': 'LGPL-3',
    'depends': ['base', 'account_accountant', 'hr'],
    'data': [
        "security/group_user.xml",
        "security/ir.model.access.csv",
        #"data/email_template_view.xml",
        "data/ir_sequence_data.xml",
        "views/disbursement_views.xml",
        "views/disbursement_type_views.xml",
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}