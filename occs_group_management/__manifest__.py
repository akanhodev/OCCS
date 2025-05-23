{
    'name': 'OCCS Group Management',
    'version': '17.0.1.0.0',
    'summary': 'Summery',
    'description': "Gestion des groupes utilisateurs d'OCCS",
    'category': 'Tools',
    'author': 'Jean-Jonathan ARRA (BOX AFRICA)',
    'website': 'https://www.box.africa',
    'license': 'LGPL-3',
    'depends': ['base','account', 'sale', 'purchase', 'helpdesk', 'crm'],
    'data': [
        'groups/group_security_view.xml',
    ],
    'installable': True,
    'auto_install': False
}
