from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Load the French terms of the new activities section."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR"], overwrite=True)
