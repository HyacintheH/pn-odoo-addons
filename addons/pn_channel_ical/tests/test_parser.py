from datetime import date

from odoo.tests import TransactionCase, tagged

from odoo.addons.pn_channel_ical.models.ical_parser import build_ics, parse_ics

from .common import read_fixture

TODAY = date(2026, 1, 1)


@tagged("post_install", "-at_install")
class TestIcalParser(TransactionCase):
    def _by_uid(self, name):
        return {s["uid"]: s for s in parse_ics(read_fixture(name), TODAY)}

    def test_date_events_use_exclusive_departure(self):
        stays = self._by_uid("airbnb.ics")
        stay = stays["airbnb-1@example.test"]
        self.assertEqual(stay["date_from"], date(2098, 3, 5))
        self.assertEqual(stay["date_to"], date(2098, 3, 10))
        self.assertEqual(stay["summary"], "Reserved")

    def test_cancelled_and_past_events_are_skipped(self):
        stays = self._by_uid("airbnb.ics")
        self.assertEqual(
            sorted(stays), ["airbnb-1@example.test", "airbnb-2@example.test"]
        )

    def test_missing_end_means_one_night(self):
        stay = self._by_uid("booking.ics")["booking-no-end@example.test"]
        self.assertEqual(stay["date_from"], date(2098, 6, 1))
        self.assertEqual(stay["date_to"], date(2098, 6, 2))

    def test_datetimes_are_converted_to_local_dates(self):
        # 23:30 UTC is already the next day in Paris.
        stay = self._by_uid("abritel.ics")["abritel-1@example.test"]
        self.assertEqual(stay["date_from"], date(2098, 3, 21))
        self.assertEqual(stay["date_to"], date(2098, 3, 23))

    def test_empty_feed(self):
        self.assertEqual(parse_ics(read_fixture("empty.ics"), TODAY), [])

    def test_invalid_feed_raises(self):
        with self.assertRaises(ValueError):
            parse_ics(read_fixture("invalid.ics"), TODAY)

    def test_build_ics_publishes_dates_only(self):
        content = build_ics(
            [("pn-1@pn-channel-ical", date(2098, 3, 5), date(2098, 3, 10))]
        ).decode()
        self.assertIn("DTSTART;VALUE=DATE:20980305", content)
        self.assertIn("DTEND;VALUE=DATE:20980310", content)
        self.assertIn("SUMMARY:Indisponible", content)
        self.assertEqual(
            parse_ics(content.encode(), TODAY)[0]["date_from"], date(2098, 3, 5)
        )
