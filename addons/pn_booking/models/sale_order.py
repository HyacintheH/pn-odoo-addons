from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    pn_booking_ids = fields.One2many("pn.booking", "sale_order_id")

    def action_confirm(self):
        result = super().action_confirm()
        # A deposit paid on the portal confirms the order: confirm the booking.
        bookings = self.pn_booking_ids.filtered(
            lambda booking: booking.state in ("draft", "option")
        )
        if bookings:
            bookings.action_confirm()
        return result
