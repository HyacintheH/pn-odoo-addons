from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import enable_english, set_seo


def migrate(cr, version):
    """English next to French, then the French terms and the SEO texts of every page."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    enable_english(env)
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR"], overwrite=True)
    set_seo(env)
