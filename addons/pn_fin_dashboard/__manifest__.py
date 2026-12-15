{
    "name": "Pause Normande - Financial dashboard",
    "summary": "Sales, purchases, margin, growth and concentration of the partners",
    "version": "19.0.1.2.0",
    "category": "Accounting",
    "website": "https://github.com/HyacintheH/pn-odoo-addons",
    "author": "Pause Normande",
    "license": "AGPL-3",
    "depends": ["account", "pn_base", "pn_booking", "web"],
    "data": [
        "security/ir.model.access.csv",
        "views/pn_fin_report_views.xml",
        "views/res_config_settings_views.xml",
        "views/menu.xml",
    ],
    "assets": {
        "web.assets_backend": ["pn_fin_dashboard/static/src/dashboard/*"],
    },
}
