{
    "name": "Pause Normande - iCal channels",
    "summary": "Synchronise Airbnb, Booking and Abritel calendars through iCal",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "website": "https://github.com/HyacintheH/pn-odoo-addons",
    "author": "Pause Normande",
    "license": "AGPL-3",
    "depends": ["mail"],
    "external_dependencies": {"python": ["icalendar", "requests"]},
    "data": [
        "security/ir.model.access.csv",
        "data/pn_channel_data.xml",
        "data/ir_cron.xml",
        "views/pn_channel_event_views.xml",
        "views/pn_channel_views.xml",
        "views/menu.xml",
    ],
}
