{
    'name': 'Helpdesk SAV',
    'version': '1.0',
    'category': 'Services/Helpdesk',
    'summary': 'Extension du helpdesk pour la gestion SAV',
    'description': """
        Extension du module helpdesk pour une meilleure gestion du SAV :
        - Services et motifs
        - Gestion des escalades
        - Historique des escalades
    """,
    'depends': [
        'base',
        'helpdesk',
        'sav_contract_management',
        'purchase_occs'
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/mail_template.xml',
        'wizards/helpdesk_ticket_escalation_wizard_view.xml',
        'wizards/helpdesk_ticket_assign_wizard_view.xml',
        'wizards/helpdesk_ticket_solved_wizard.xml',
        'wizards/helpdesk_ticket_return_wizard.xml',
        'views/helpdesk_rootcause_views.xml',
        'views/helpdesk_service_views.xml',
        'views/helpdesk_reason_views.xml',
        'views/helpdesk_ticket_views.xml',
        'views/helpdesk_stage_views.xml',
        'views/helpdesk_sla_views.xml',
        'views/helpdesk_ticket_escalation_views.xml',
        'views/helpdesk_team.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}