from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import enable_german_dutch, set_seo


def migrate(cr, version):
    """German and Dutch versions of the site."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    enable_german_dutch(env)
    set_seo(env)
