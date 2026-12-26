{
    "name": "Pause Normande - Content",
    "summary": "Weekly blog draft written by Gemini, posted to social networks on publication",
    "version": "19.0.1.7.0",
    "category": "Website",
    "website": "https://github.com/HyacintheH/pn-odoo-addons",
    "author": "Pause Normande",
    "license": "AGPL-3",
    "depends": ["pn_website"],
    "external_dependencies": {"python": ["requests"]},
    "assets": {
        "web.assets_frontend": ["pn_content/static/src/css/pn_content.css"],
    },
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "data/blog_data.xml",
        "views/blog_post_views.xml",
        "views/blog_blog_views.xml",
        "views/blog_templates.xml",
    ],
}
