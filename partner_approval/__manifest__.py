{
    'name': 'Validation des clients/Fournisseurs',
    'version': '17.0.1.0.0',
    'summary': 'Summery',
    'description': 'Description',
    'category': 'Contacts',
    'author': '(BOX AFRICA)',
    'website': 'htts://www.box.africa',
    'license': 'OPL-1',
    'depends': [
        'base', 'contacts', 'workflow_engine'
    ],
    'data': [
        'data/workflow_res_partner.xml',
        'views/res_partner_view.xml',
    ],
    'installable': True,
    'auto_install': False
}
