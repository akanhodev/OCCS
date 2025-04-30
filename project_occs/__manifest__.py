# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Personnalisation Projet OCCS',
    'version': '0.1',
    'summary': 'Module permettant la personnalisation des projet Odoo pour OCCS',
    'sequence': 1,
    'description':
        """ 
        """,
    'category': 'Customization',
    'author': 'BOX AFRICA',
    'license': 'LGPL-3',
    'support': 'info@box.africa',
    'depends': ['base', 'project', 'crm', 'crm_occs' , 'purchase_consultation'],
    'data': [
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        'wizards/project_manager_assign_wizard_views.xml',
        "views/project_template_view.xml",
        "views/project_view.xml"
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}