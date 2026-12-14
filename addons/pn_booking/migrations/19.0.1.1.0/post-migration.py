from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The cleaning is included in the price: stop selling the cleaning fee."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    fee = env.ref("pn_base.product_cleaning_fee", raise_if_not_found=False)
    if fee:
        fee.sale_ok = False
