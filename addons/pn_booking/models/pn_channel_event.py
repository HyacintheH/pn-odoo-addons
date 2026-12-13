from odoo import api, fields, models


class PnChannelEvent(models.Model):
    _inherit = "pn.channel.event"

    booking_ids = fields.One2many("pn.booking", "event_id")

    @api.model_create_multi
    def create(self, vals_list):
        events = super().create(vals_list)
        events._pn_booking_ensure()
        return events

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get("pn_booking_no_sync"):
            if "date_from" in vals or "date_to" in vals:
                self._pn_booking_sync_dates()
            if "state" in vals or "is_ignored" in vals:
                self._pn_booking_follow()
        return result

    def _pn_booking_imported(self):
        """Events of the platforms: the ones that carry a booking to complete."""
        return self.filtered(lambda event: not event.channel_id.is_manual)

    def _pn_booking_ensure(self):
        """Give each active imported stay a booking, to complete by hand."""
        Booking = self.env["pn.booking"].sudo()
        for event in self._pn_booking_imported():
            if event.state != "active" or event.is_ignored or event.booking_ids:
                continue
            Booking.create(
                {
                    "channel_id": event.channel_id.id,
                    "event_id": event.id,
                    "date_from": event.date_from,
                    "date_to": event.date_to,
                    "state": "to_complete",
                }
            )

    def _pn_booking_sync_dates(self):
        for event in self._pn_booking_imported():
            event.booking_ids.sudo().with_context(pn_booking_no_sync=True).write(
                {"date_from": event.date_from, "date_to": event.date_to}
            )

    def _pn_booking_follow(self):
        """Keep the bookings in line with the status of their imported stay."""
        for event in self._pn_booking_imported():
            bookings = event.booking_ids.sudo()
            if event.state == "cancelled":
                bookings.filtered(lambda b: b.state != "cancelled").write(
                    {"state": "cancelled"}
                )
            elif event.is_ignored:
                bookings.filtered(lambda b: b._is_blank()).unlink()
            else:
                bookings.filtered(lambda b: b.state == "cancelled").write(
                    {"state": "to_complete"}
                )
        self._pn_booking_ensure()
