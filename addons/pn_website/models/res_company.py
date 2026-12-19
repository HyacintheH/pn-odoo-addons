import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = "res.company"

    pn_registration_number = fields.Char(
        string="Tourist accommodation registration number",
        help="Number given by the town hall for a furnished tourist accommodation. "
        "It is shown in the legal notice.",
    )
    pn_reviews_widget_id = fields.Char(
        string="Reviews widget ID",
        help="Identifier of the Elfsight reviews widget (the part after "
        "'elfsight-app-' in its embed code). When set, the widget replaces the "
        "review extracts of the website.",
    )

    @api.constrains("pn_reviews_widget_id")
    def _check_pn_reviews_widget_id(self):
        for company in self:
            value = company.pn_reviews_widget_id
            if value and not re.fullmatch(r"[0-9a-fA-F-]{8,64}", value):
                raise ValidationError(
                    self.env._(
                        "The reviews widget ID looks like 1a2b3c4d-1234-abcd-..."
                    )
                )
