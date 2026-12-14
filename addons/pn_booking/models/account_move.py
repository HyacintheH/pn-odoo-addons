from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    pn_forecast = fields.Boolean(
        string="Forecast",
        copy=False,
        help="Draft invoice standing for a stay not yet paid, kept up to date "
        "from the booking. It is cleared when the invoice is posted.",
    )

    def _post(self, soft=True):
        self.filtered("pn_forecast").write({"pn_forecast": False})
        return super()._post(soft=soft)
