from datetime import date

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestIcalExport(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.booking = cls.env.ref("pn_channel_ical.channel_booking")
        cls.owners = cls.env.ref("pn_channel_ical.channel_owners")
        events = cls.env["pn.channel.event"]
        events.create(
            {
                "channel_id": cls.airbnb.id,
                "date_from": date(2098, 3, 5),
                "date_to": date(2098, 3, 10),
                "summary": "Secret guest name",
            }
        )
        events.create(
            {
                "channel_id": cls.booking.id,
                "date_from": date(2098, 4, 1),
                "date_to": date(2098, 4, 4),
                "summary": "Secret guest name",
            }
        )
        events.create(
            {
                "channel_id": cls.owners.id,
                "date_from": date(2098, 5, 1),
                "date_to": date(2098, 5, 3),
                "summary": "Secret family stay",
            }
        )
        events.create(
            {
                "channel_id": cls.booking.id,
                "date_from": date(2098, 7, 1),
                "date_to": date(2098, 7, 3),
                "is_ignored": True,
            }
        )
        events.create(
            {
                "channel_id": cls.booking.id,
                "date_from": date(2098, 6, 1),
                "date_to": date(2098, 6, 3),
                "state": "cancelled",
            }
        )

    def _get(self, token):
        return self.url_open(f"/pn/ical/{token}.ics")

    def test_feed_has_the_other_channels_only(self):
        response = self._get(self.airbnb.export_token)
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/calendar", response.headers["Content-Type"])
        body = response.text
        self.assertNotIn("DTSTART;VALUE=DATE:20980305", body)  # its own stay
        self.assertIn("DTSTART;VALUE=DATE:20980401", body)  # Booking
        self.assertIn("DTSTART;VALUE=DATE:20980501", body)  # owners
        self.assertNotIn("DTSTART;VALUE=DATE:20980601", body)  # cancelled
        self.assertNotIn("DTSTART;VALUE=DATE:20980701", body)  # ignored

    def test_feed_does_not_leak_guest_data(self):
        body = self._get(self.airbnb.export_token).text
        self.assertNotIn("Secret", body)
        self.assertIn("SUMMARY:Indisponible", body)

    def test_unknown_token_is_not_found(self):
        self.assertEqual(self._get("not-a-token").status_code, 404)

    def test_inactive_channel_is_not_found(self):
        token = self.airbnb.export_token
        self.airbnb.active = False
        self.assertEqual(self._get(token).status_code, 404)

    def test_manual_channel_has_no_feed(self):
        self.assertEqual(self._get(self.owners.export_token).status_code, 404)
