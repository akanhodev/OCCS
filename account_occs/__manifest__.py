{
    'name': 'Personnalisation Comptable OCCS',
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
        'contacts',
        'project_occs',
        'purchase_occs',
        'crm_occs'
    ],
    'data': [
        "security/security_view.xml",
        "security/ir.model.access.csv",
        "reports/general_ledger_report.xml",
        "wizards/account_move_reject_wizard_view.xml",
        "views/account_move_view.xml",
        "views/rees_partner_view.xml",
    ],
    'installable': True,
    'auto_install': False
}
