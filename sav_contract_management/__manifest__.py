{
    "name": "SAV Contract Management Advanced",
    "version": "2.0",
    "category": "Services",
    "summary": "Gestion avancée des contrats de service après-vente",
    "depends": [
        "base", "product", "sale_management", "mail",
        #"helpdesk",
        "purchase_occs"
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/sav_contract_sequence.xml",
        "views/sav_contract_views.xml",
        "data/cron.xml",
        "report/sav_contract_report.xml"
    ],
    "application": True,
    "installable": True
}
