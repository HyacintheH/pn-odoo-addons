import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

KEY_CODE_RE = re.compile(r"^\d{4}$")


class ResCompany(models.Model):
    _inherit = "res.company"

    pn_key_box_code = fields.Char(
        string="Key box code",
        help="Four digits, sent to the guests the day before their arrival.",
    )
    pn_cohost_id = fields.Many2one(
        "res.partner",
        string="Co-host",
        help="Welcomes the guests; the name and the phone number of this contact "
        "are given in the e-mail sent a week before the arrival.",
    )
    pn_review_url = fields.Char(
        string="Review page",
        help="Address of the page where the guests are asked for a review, "
        "given in the e-mail sent after the stay (for example a Google Maps page).",
    )
    pn_mail_signature = fields.Char(
        string="E-mail signature",
        help="Name signing the e-mails to the guests. The company name when empty.",
    )

    @api.constrains("pn_review_url")
    def _check_pn_review_url(self):
        for company in self:
            url = company.pn_review_url
            if url and not url.startswith("https://"):
                raise ValidationError(
                    self.env._("The review page must be an https address.")
                )

    @api.constrains("pn_key_box_code")
    def _check_pn_key_box_code(self):
        for company in self:
            code = company.pn_key_box_code
            if code and not KEY_CODE_RE.match(code):
                raise ValidationError(
                    self.env._("The key box code must have exactly four digits.")
                )
