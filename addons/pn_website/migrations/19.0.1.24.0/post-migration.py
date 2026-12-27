from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import EXTRA_LANGUAGES, set_seo


def migrate(cr, version):
    """New texts and SEO of the studio, in every language."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR", *EXTRA_LANGUAGES], overwrite=True)
    set_seo(env)
