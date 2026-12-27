from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import EXTRA_LANGUAGES, set_seo


def migrate(cr, version):
    """The studio page is rewritten: menu name, texts and SEO in every language."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    menu = env.ref("pn_website.menu_studio", raise_if_not_found=False)
    if menu:
        # The main menu record is protected from updates: rename it here, along
        # with the copy each website holds.
        env["website.menu"].search([("url", "=", menu.url)]).with_context(
            lang="en_US"
        ).name = "Recording studio"
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR", *EXTRA_LANGUAGES], overwrite=True)
    set_seo(env)
