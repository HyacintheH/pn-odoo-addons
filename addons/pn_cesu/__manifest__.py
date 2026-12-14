{
    "name": "Pause Normande - CESU",
    "summary": "Cleaning hours of the housekeeper and the monthly CESU invoice",
    "version": "19.0.1.0.0",
    "category": "Human Resources",
    "website": "https://github.com/HyacintheH/pn-odoo-addons",
    "author": "Pause Normande",
    "license": "AGPL-3",
    "depends": ["account", "hr_attendance", "pn_base", "pn_booking"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "report/pn_cesu_report.xml",
        "views/pn_cesu_month_views.xml",
        "views/res_config_settings_views.xml",
        "views/menu.xml",
    ],
    "installable": True,
}
