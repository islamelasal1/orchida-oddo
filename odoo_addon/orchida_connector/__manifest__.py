{
    "name": "Orchida Odoo Connector — e-Invoicing",
    "summary": "Bi-directional e-invoicing integration with the Orchida tax platform "
               "(ETA / ZATCA / FTA / DGI / OTA). Automatic submission on posting, "
               "live status inside Odoo, draft vendor bills from supplier invoices.",
    "version": "17.0.1.2.0",
    "category": "Accounting/Accounting",
    "author": "Orchida Soft",
    "website": "https://orchidatax.com",
    "license": "LGPL-3",
    "depends": ["account"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/orchida_security.xml",
        "security/ir.model.access.csv",
        "wizards/orchida_wizard_views.xml",
        "views/account_move_views.xml",
        "views/account_tax_views.xml",
        "views/res_partner_views.xml",
        "views/orchida_sync_log_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "application": True,
    "installable": True,
}
