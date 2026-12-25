from datetime import timedelta

from odoo import api, fields, models
from odoo.addons.pn_booking.models.pn_stay_mixin import DEPOSIT_PERCENT

HOLD_HOURS = 1


class PnBooking(models.Model):
    _inherit = "pn.booking"

    hold_until = fields.Datetime(
        copy=False,
        help="A booking made on the website keeps its dates until then; "
        "if the deposit is not paid by then the dates are released.",
    )

    @api.model
    def _web_quote(self, date_from, date_to, adults, studio=False):
        """Price of a stay as shown on the website."""
        # The visitors are anonymous, the prices are not theirs to read.
        booking = self.sudo()
        nights = (date_to - date_from).days
        night_price = booking._default_price_night()
        tax = booking.env.ref("pn_base.product_tourist_tax").product_variant_id
        supplement = 0.0
        if studio:
            supplement = max(booking._studio_price(nights) - nights * night_price, 0.0)
        # Rounded: floats such as 6.6000000000000005 must never reach the page.
        lodging = round(nights * night_price + supplement, 2)
        tourist_tax = round(adults * nights * tax.lst_price, 2)
        total = round(lodging + tourist_tax, 2)
        return {
            "nights": nights,
            "night_price": night_price,
            "lodging": lodging,
            "studio": bool(studio),
            "studio_supplement": supplement,
            "tourist_tax": tourist_tax,
            "total": total,
            "deposit": round(total * DEPOSIT_PERCENT, 2),
        }

    def _hold(self):
        until = fields.Datetime.now() + timedelta(hours=HOLD_HOURS)
        self.write({"hold_until": until})
        for booking in self:
            booking._notify_staff("request")

    def action_confirm(self):
        """Tell the notification group when a website booking is paid."""
        website = self.filtered(lambda b: b.hold_until and b.state != "confirmed")
        result = super().action_confirm()
        for booking in website:
            booking._notify_staff("confirmed")
        return result

    @api.model
    def _cron_release_holds(self):
        """Release the dates of the website bookings whose deposit is unpaid."""
        expired = self.search(
            [("state", "=", "option"), ("hold_until", "<", fields.Datetime.now())]
        )
        for booking in expired:
            orders = booking.sale_order_id.filtered(
                lambda order: order.state in ("draft", "sent")
            )
            if orders:
                orders.with_context(disable_cancel_warning=True).action_cancel()
            booking.action_cancel()
            booking.hold_until = False
