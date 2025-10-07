{
    "name": "Invoice Without Header/Footer (Odoo 18)",
    "version": "1.0.4",
    "summary": "Removes header & footer for INVOICE PDFs only by calling a minimal layout (no fragile xpath).",
    "author": "3RT / ChatGPT",
    "website": "https://example.com",
    "category": "Accounting/Reporting",
    "license": "LGPL-3",
    "depends": ["account"],
    "data": [
        "views/report_invoice_noheader.xml"
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False
}