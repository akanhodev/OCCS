{
    'name': 'Consultation de Prix',
    'version': '1.0',
    'category': 'Purchase',
    'summary': 'Gestion des consultations de prix fournisseurs',
    'author': 'BOX AFRICA',
    'license': 'LGPL-3',
    'support': 'info@box.africa',
    'depends': ['base', 'mail', 'purchase', 'purchase_occs', 'purchase_requisition'],
    'data': [
        'security/consultation_security.xml',
        'security/ir.model.access.csv',
        'views/consultation_view.xml',
        'data/sequence.xml',
    ],
    'installable': True,
    'application': True,
}