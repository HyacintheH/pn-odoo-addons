from datetime import timedelta

from odoo import fields, models


class PnChannel(models.Model):
    _inherit = "pn.channel"

    partner_id = fields.Many2one(
        "res.partner",
        string="Accounting partner",
        help="Customer invoiced for the stays of this channel (the platform that "
        "pays us, or the generic direct customer).",
    )
    commission_rate = fields.Float(
        string="Commission (%)",
        digits=(5, 2),
        help="Commission of the platform on the nights, used for the forecast.",
    )
    payment_fee_rate = fields.Float(
        string="Payment fee (%)",
        digits=(5, 2),
        help="Payment service fee of the platform, used for the forecast.",
    )
    tourist_tax_by_platform = fields.Boolean(
        string="Tourist tax collected by the platform",
        help="The platform collects and remits the tourist tax: it is not invoiced.",
    )

    def _average_night_price(self):
        """Average price of a night over the last 12 months, 0 if unknown."""
        self.ensure_one()
        since = fields.Date.context_today(self) - timedelta(days=365)
        rows = (
            self.env["pn.booking"]
            .sudo()
            ._read_group(
                [
                    ("channel_id", "=", self.id),
                    ("state", "=", "confirmed"),
                    ("amount_gross", ">", 0),
                    ("date_to", ">=", since),
                ],
                [],
                ["amount_gross:sum", "nights:sum"],
            )
        )
        gross, nights = rows[0] if rows else (0.0, 0)
        return gross / nights if nights else 0.0
