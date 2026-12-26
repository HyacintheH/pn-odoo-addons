from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The header button now leads to the booking: drop its menu duplicate."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    menu = env.ref("pn_website.menu_booking", raise_if_not_found=False)
    if menu:
        menu.unlink()
