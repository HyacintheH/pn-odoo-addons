from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    pn_first_name = fields.Char(
        string="First name",
        help="Used to greet the guest in the e-mails. The full name is used when "
        "it is empty.",
    )
