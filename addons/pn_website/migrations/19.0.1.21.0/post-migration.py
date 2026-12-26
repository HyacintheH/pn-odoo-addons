from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import set_blog


def migrate(cr, version):
    """The blog of the rental, installed as a new dependency."""
    set_blog(api.Environment(cr, SUPERUSER_ID, {}))
