{
    "name": "Import Lignes PNM",
    "version": "1.0",
    "category": "Tools",
    "depends": ["base", "account"],
    "data": [
        "security/ir.model.access.csv",
        "data/lot_import_data.xml",
        "wizards/import_pnm_wizard.xml",
        "views/donnee_importee_views.xml",
        "views/lot_import_views.xml",
        "views/pnm_configuration_views.xml"
    ],
    "installable": True,
    "application": True
}
