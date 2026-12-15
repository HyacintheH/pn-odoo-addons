from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Reload the French terms: translations kept from older versions were stale."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR"], overwrite=True)
