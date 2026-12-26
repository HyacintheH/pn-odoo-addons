from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestCalendar(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.guest = cls.env["res.partner"].create({"name": "Test Guest"})

    def _direct(self, date_from, date_to):
        return self.env["pn.booking"].create(
            {
                "partner_id": self.guest.id,
                "date_from": date_from,
                "date_to": date_to,
                "state": "confirmed",
            }
        )

    def test_calendar_stops_at_last_night(self):
        """The departure day is not coloured, and stays free for an arrival."""
        booking = self._direct(date(2098, 3, 3), date(2098, 3, 4))
        self.assertEqual(booking.last_night, date(2098, 3, 3))
        self.assertEqual(booking.event_id.last_night, date(2098, 3, 3))
        following = self._direct(date(2098, 3, 4), date(2098, 3, 6))
        self.assertEqual(following.event_id.state, "active")

    def test_move_on_calendar(self):
        booking = self._direct(date(2098, 3, 3), date(2098, 3, 5))
        booking.write({"date_from": "2098-03-10", "last_night": "2098-03-12"})
        self.env.flush_all()
        self.assertEqual(booking.date_to, date(2098, 3, 13))
        self.assertEqual(booking.event_id.date_to, date(2098, 3, 13))

    def test_draw_on_calendar(self):
        """The departure changed in the form wins over the drawn dates."""
        drawn = {"default_date_from": "2098-03-03", "default_last_night": "2098-03-05"}
        model = self.env["pn.booking"].with_context(**drawn)
        self.assertEqual(model.default_get(["date_to"])["date_to"], date(2098, 3, 6))
        booking = model.create(
            {
                "partner_id": self.guest.id,
                "date_from": "2098-03-03",
                "date_to": "2098-03-08",
            }
        )
        self.assertEqual(booking.date_to, date(2098, 3, 8))
        self.assertEqual(booking.last_night, date(2098, 3, 7))
