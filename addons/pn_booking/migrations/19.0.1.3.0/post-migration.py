from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Quotes already asking the 30 % deposit get the new checkbox ticked."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    orders = env["sale.order"].search(
        [("require_payment", "=", True), ("prepayment_percent", "=", 0.3)]
    )
    orders.pn_deposit = True
