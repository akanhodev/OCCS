# -*- coding: utf-8 -*-
{
    'name': 'PV de Recette - Flux de Validation',
    'version': '17.0.1.0.0',
    'category': 'Inventory/Purchase',
    'summary': 'Gestion des Procès-Verbaux Fournisseur avec workflow de validation multi-niveaux',
    'description': """
        Module de gestion des PV de recette avec workflow de validation:
        - Création par Magasinier ou Chef de projet
        - Validation hiérarchique (Manager Projets, Senior Manager, Achats)
        - Déblocage automatique des factures
        - Traçabilité complète des validations
    """,
    'author': 'Votre Entreprise',
    'website': 'https://www.votreentreprise.com',
    'depends': ['base', 'stock', 'purchase', 'account', 'project'],
    'data': [
        'security/pv_fournisseur_security.xml',
        'security/ir.model.access.csv',
        'data/pv_sequence.xml',
        'data/mail_template.xml',
        # 'data/workflow.xml',
        'reports/pv_fournisseur_report.xml',
        'views/pv_fournisseur_views.xml',
        'views/pv_reject_wizard_views.xml',
        'views/pv_fournisseur_menu.xml',
        
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}