from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import EXTRA_LANGUAGES, enable_extra_languages


def migrate(cr, version):
    """Everything a guest reads, in every language."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    enable_extra_languages(env)
    modules = env["ir.module.module"].search(
        [("name", "in", ["pn_booking", "pn_website"])]
    )
    modules._update_translations(["fr_FR", *EXTRA_LANGUAGES], overwrite=True)
