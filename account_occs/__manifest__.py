{
    'name': 'Personnalisation OCCS',
    'version': '17.0.1.0.0',
    'summary': 'Summery',
    'description': 'Description',
    'category': 'accounting',
    'author': 'BOX AFRICA',
    'website': 'https://www.box.africa',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'account',
        'hr',
        'project',
        'contact',
        'project_occs',
        'purchase_occs'
    ],
    'data': [
        "views/account_move_view.xml",
    ],
    'installable': True,
    'auto_install': False
}
