from odoo import SUPERUSER_ID, api
from odoo.addons.pn_website.hooks import enable_english


def migrate(cr, version):
    """Language selector shows "English" and the French terms are reloaded."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    enable_english(env)
    module = env["ir.module.module"].search([("name", "=", "pn_website")])
    module._update_translations(["fr_FR"], overwrite=True)
