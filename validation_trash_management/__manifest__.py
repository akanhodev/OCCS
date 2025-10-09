{
    'name': 'Corbeille de validation',
    'version': '17.0.1.0.0',
    'summary': "Corbeille de validation",
    'description': 'Description',
    'category': 'Tools',
    'author': 'BOX AFRICA',
    'website': 'https://www.box.Africa',
    'license': 'GPL-3',
    'depends': [
        "workflow_engine",
        "sale_management",
        "purchase",
        "account"
    ],
    'data': [
        "security/ir.model.access.csv",
        "views/res_trash_validation_view.xml"
    ],
    'demo': [],
    'installable': True,
    'auto_install': False
}
