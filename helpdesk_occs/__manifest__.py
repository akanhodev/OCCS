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
    'depends': ['helpdesk'],
    'data': [
        'security/ir.model.access.csv',
        'data/mail_template.xml',
        'views/helpdesk_rootcause_views.xml',
        'views/helpdesk_service_views.xml',
        'views/helpdesk_reason_views.xml',
        'views/helpdesk_ticket_views.xml',
        'views/helpdesk_stage_views.xml',
        'wizards/helpdesk_ticket_escalation_wizard_view.xml',
        'views/helpdesk_ticket_escalation_views.xml',
        'views/helpdesk_service_views.xml',
        'views/helpdesk_reason_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}