from datetime import date, datetime, timedelta
from unittest.mock import patch

import requests
from odoo.addons.pn_channel_ical.models.ical_parser import LOCAL_TZ
from odoo.addons.pn_channel_ical.models.pn_channel import PnChannel
from odoo.tests import TransactionCase, tagged

from .common import read_fixture

ALERT = "Double booking detected"


@tagged("post_install", "-at_install")
class TestChannelSync(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.booking = cls.env.ref("pn_channel_ical.channel_booking")
        cls.airbnb.import_url = "https://example.invalid/airbnb.ics"
        cls.booking.import_url = "https://example.invalid/booking.ics"
        cls.env.ref("base.user_admin").partner_id.email = "admin@example.test"

    def _sync(self, channel, fixture):
        with patch.object(PnChannel, "_fetch_ics", return_value=read_fixture(fixture)):
            channel._sync()

    def _active(self, channel):
        return channel.event_ids.filtered(lambda e: e.state == "active")

    def _alerts(self):
        return self.env["mail.activity"].search(
            [("res_model", "=", "pn.channel"), ("summary", "=", ALERT)]
        )

    def _make_event(self, channel, date_from, date_to):
        return self.env["pn.channel.event"].create(
            {"channel_id": channel.id, "date_from": date_from, "date_to": date_to}
        )

    def _apply(self, channel, offset, summary, nights=1):
        today = datetime.now(LOCAL_TZ).date()
        date_from = today + timedelta(days=offset)
        stay = {
            "uid": f"{offset}-{nights}@example.test",
            "date_from": date_from,
            "date_to": date_from + timedelta(days=nights),
            "summary": summary,
        }
        channel._apply_stays([stay], today)
        return channel.event_ids.filtered(lambda e: e.uid == stay["uid"])

    def test_airbnb_same_day_block_is_ignored(self):
        event = self._apply(self.airbnb, 0, "Airbnb (Not available)")
        self.assertTrue(event.is_ignored)
        event.is_ignored = False
        self._apply(self.airbnb, 0, "Airbnb (Not available)")
        self.assertFalse(event.is_ignored)

    def test_same_day_block_uses_the_french_date(self):
        # 23:03 UTC on 30 December is already 31 December in France.
        now = datetime(2098, 12, 31, 0, 3, tzinfo=LOCAL_TZ)
        stay = {
            "uid": "night@example.test",
            "date_from": date(2098, 12, 31),
            "date_to": date(2099, 1, 1),
            "summary": "Airbnb (Not available)",
        }
        with patch("odoo.addons.pn_channel_ical.models.pn_channel.datetime") as clock:
            clock.now.return_value = now
            self.airbnb._apply_stays([stay], date(2098, 12, 30))
        event = self.airbnb.event_ids.filtered(lambda e: e.uid == stay["uid"])
        self.assertTrue(event.is_ignored)

    def test_other_same_day_stays_are_kept(self):
        for channel, offset, summary, nights in (
            (self.airbnb, 0, "Reserved", 1),
            (self.airbnb, 0, "Airbnb (Not available)", 2),
            (self.airbnb, 5, "Airbnb (Not available)", 1),
            (self.booking, 0, "CLOSED - Not available", 1),
        ):
            event = self._apply(channel, offset, summary, nights)
            self.assertFalse(event.is_ignored, (summary, offset, nights))

    def test_import_creates_events(self):
        self._sync(self.airbnb, "airbnb.ics")
        self.assertEqual(self.airbnb.last_sync_status, "ok")
        self.assertEqual(
            sorted(self.airbnb.event_ids.mapped("uid")),
            ["airbnb-1@example.test", "airbnb-2@example.test"],
        )

    def test_resync_updates_and_cancels(self):
        self._sync(self.airbnb, "airbnb.ics")
        self._sync(self.airbnb, "airbnb_changed.ics")
        events = {e.uid: e for e in self.airbnb.event_ids}
        self.assertEqual(events["airbnb-1@example.test"].date_from, date(2098, 3, 6))
        self.assertEqual(events["airbnb-2@example.test"].state, "cancelled")
        self.assertEqual(events["airbnb-3@example.test"].state, "active")

    def test_resync_is_idempotent(self):
        self._sync(self.airbnb, "airbnb.ics")
        count = len(self.airbnb.event_ids)
        self._sync(self.airbnb, "airbnb.ics")
        self.assertEqual(len(self.airbnb.event_ids), count)

    def test_failure_keeps_events_and_alerts_after_three(self):
        self._sync(self.airbnb, "airbnb.ics")
        error = requests.ConnectionError("network down")
        with patch.object(PnChannel, "_fetch_ics", side_effect=error):
            self.airbnb._sync()
            self.assertEqual(self.airbnb.last_sync_status, "error")
            self.assertEqual(self.airbnb.failure_count, 1)
            self.assertFalse(self.airbnb.activity_ids)
            self.airbnb._sync()
            self.airbnb._sync()
        self.assertEqual(len(self._active(self.airbnb)), 2)
        self.assertEqual(len(self.airbnb.activity_ids), 1)
        self._sync(self.airbnb, "airbnb.ics")
        self.assertEqual(self.airbnb.failure_count, 0)
        self.assertEqual(self.airbnb.last_sync_status, "ok")

    def test_invalid_feed_is_an_error(self):
        self._sync(self.airbnb, "invalid.ics")
        self.assertEqual(self.airbnb.last_sync_status, "error")
        self.assertFalse(self.airbnb.event_ids)

    def test_empty_feed_guard(self):
        for day in (1, 11, 21):
            self._make_event(self.airbnb, date(2098, 8, day), date(2098, 8, day + 2))
        self._sync(self.airbnb, "empty.ics")
        self.assertEqual(self.airbnb.last_sync_status, "error")
        self.assertEqual(len(self._active(self.airbnb)), 3)

    def test_small_empty_feed_cancels_events(self):
        self._make_event(self.airbnb, date(2098, 8, 1), date(2098, 8, 3))
        self._sync(self.airbnb, "empty.ics")
        self.assertEqual(self.airbnb.last_sync_status, "ok")
        self.assertFalse(self._active(self.airbnb))

    def test_manual_channel_is_never_synchronised(self):
        owners = self.env.ref("pn_channel_ical.channel_owners")
        owners.import_url = "https://example.invalid/owners.ics"
        with patch.object(PnChannel, "_fetch_ics") as fetch:
            owners._sync()
        fetch.assert_not_called()

    def test_overlap_is_reported_once(self):
        self._sync(self.airbnb, "airbnb.ics")
        self._sync(self.booking, "booking.ics")
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertEqual(len(self._alerts()), 1)
        mails = self.env["mail.mail"].search([("subject", "=", ALERT)])
        self.assertEqual(len(mails), 1)
        self.assertEqual(mails.email_to, "admin@example.test")
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertEqual(len(self._alerts()), 1)

    def test_moved_event_is_reported_again(self):
        first = self._make_event(self.airbnb, date(2098, 9, 1), date(2098, 9, 5))
        self._make_event(self.booking, date(2098, 9, 3), date(2098, 9, 6))
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertEqual(len(self._alerts()), 1)
        first.write({"date_from": date(2098, 9, 2)})
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertEqual(len(self._alerts()), 2)

    def test_same_day_turnover_is_not_an_overlap(self):
        self._make_event(self.airbnb, date(2098, 7, 1), date(2098, 7, 5))
        later = self._make_event(self.booking, date(2098, 7, 5), date(2098, 7, 8))
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertFalse(self._alerts())
        self.assertFalse(later.has_overlap)

    def test_owner_block_overlaps_a_platform_stay(self):
        owners = self.env.ref("pn_channel_ical.channel_owners")
        self._make_event(self.airbnb, date(2098, 10, 1), date(2098, 10, 5))
        block = self._make_event(owners, date(2098, 10, 4), date(2098, 10, 6))
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertEqual(len(self._alerts()), 1)
        self.assertTrue(block.has_overlap)

    def test_ignored_event_is_not_reported_as_overlap(self):
        self._make_event(self.airbnb, date(2098, 11, 1), date(2098, 11, 5))
        closure = self._make_event(self.booking, date(2098, 11, 3), date(2098, 11, 20))
        closure.is_ignored = True
        self.env["pn.channel.event"]._detect_overlaps()
        self.assertFalse(self._alerts())
        self.assertFalse(closure.has_overlap)

    def test_resync_keeps_the_ignored_flag(self):
        self._sync(self.airbnb, "airbnb.ics")
        event = self.airbnb.event_ids.filtered(
            lambda e: e.uid == "airbnb-1@example.test"
        )
        event.is_ignored = True
        self._sync(self.airbnb, "airbnb_changed.ics")
        self.assertTrue(event.is_ignored)
        self.assertEqual(event.date_from, date(2098, 3, 6))

    def test_display_name_shows_channel_and_nights(self):
        event = self._make_event(self.airbnb, date(2098, 5, 1), date(2098, 5, 4))
        self.assertEqual(event.display_name, "Airbnb - 3 nights")
        event.date_to = date(2098, 5, 2)
        self.assertEqual(event.display_name, "Airbnb - 1 night")

    def test_display_name_of_manual_event_includes_summary(self):
        owners = self.env["pn.channel"].search([("is_manual", "=", True)], limit=1)
        event = self._make_event(owners, date(2098, 5, 1), date(2098, 5, 3))
        event.summary = "Works"
        self.assertEqual(event.display_name, f"{owners.name} - Works - 2 nights")
