{
    'name': 'Gestion des Achats Avancée',
    'version': '17.0.1.0.0',
    'category': 'Purchase',
    'summary': 'Extension du module achat avec validation multi-niveaux',
    'description': """
        Extension du module achat incluant :
        - Validation avancée des fournisseurs
        - Gestion des demandes d'achats
        - Validation multi-niveaux des bons de commandes
    """,
    'author': 'BOX AFRICA',
    'website': 'https://www.box.africa',
    'depends': ['purchase', 'base', 'mail' , 'purchase_requisition', 'sale', 'crm_occs'],
    'data': [
        'security/res_group_view.xml',
        'security/ir.model.access.csv',
        'reports/report_templates.xml',
        'reports/purchase_order_templates_occs.xml',
        'reports/purchase_quotation_templates_occs.xml',
        'reports/purchase_reports.xml',
        'data/cron_job_compute_savings.xml',
        'views/domaine_view.xml',
        'views/nature_depense_view.xml',
        'views/product_category_view.xml',
        'views/project_project_view.xml',
        "wizards/purchase_order_reject_wizard_view.xml",
        "views/res_company_view.xml",
        "views/crm_lead_view.xml",
        'views/purchase_order_views.xml',
        'views/sale_order_view.xml',
        'views/purchase_requisition_view.xml',
        'views/res_company_view.xml',
        'views/res_partner_views.xml',
    ],
    'assets': {},
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}