from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import set_seo


def migrate(cr, version):
    """SEO review: titles, descriptions, share image, French terms."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR"], overwrite=True)
    set_seo(env)
