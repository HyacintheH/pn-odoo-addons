from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    pn_import_commission = fields.Boolean(
        string="Imported commission bill",
        copy=False,
        help="Commission bill prepared by the import of a platform export.",
    )
