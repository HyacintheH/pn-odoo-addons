from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    pn_registration_number = fields.Char(
        string="Tourist accommodation registration number",
        help="Number given by the town hall for a furnished tourist accommodation. "
        "It is shown in the legal notice.",
    )
