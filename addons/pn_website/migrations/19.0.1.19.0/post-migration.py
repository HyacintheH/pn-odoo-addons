from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import enable_extra_languages, set_seo


def migrate(cr, version):
    """More languages for the site."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    enable_extra_languages(env)
    set_seo(env)
