{
    "name": "Pause Normande - Website",
    "summary": "Website pages, legal pages, SEO and redirections of the rental",
    "version": "19.0.1.21.0",
    "category": "Website",
    "website": "https://github.com/HyacintheH/pn-odoo-addons",
    "author": "Pause Normande",
    "license": "AGPL-3",
    "depends": ["website_blog", "pn_booking"],
    "data": [
        "data/website_data.xml",
        "data/ir_cron.xml",
        "views/res_company_views.xml",
        "views/pages.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "pn_website/static/src/css/pn_website.css",
            "pn_website/static/src/js/pn_calendar.js",
        ],
    },
    "post_init_hook": "post_init_hook",
}
