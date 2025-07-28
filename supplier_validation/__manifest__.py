{
    'name': 'Supplier Validation',
    'version': '17.0.1.0.0',
    'category': 'Purchases',
    'summary': 'Validation workflow for supplier activation',
    'author': 'Jean-Jonathan ARRA (BOX AFRICA)',
    'depends': ['base', 'purchase', 'account', 'mail'],
    'data': [
        'security/supplier_validation_security.xml',
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': True,
}
