from datetime import date, timedelta

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestBooking(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.owners = cls.env.ref("pn_channel_ical.channel_owners")
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.guest = cls.env["res.partner"].create(
            {"name": "Test Guest", "email": "guest@example.test"}
        )
        cls.env.ref("pn_base.product_night").list_price = 100
        cls.env.ref("pn_base.product_tourist_tax").list_price = 1.5

    def _event(self, channel, date_from, date_to, **vals):
        return self.env["pn.channel.event"].create(
            {
                "channel_id": channel.id,
                "date_from": date_from,
                "date_to": date_to,
                **vals,
            }
        )

    def _direct(self, date_from, date_to, **vals):
        return self.env["pn.booking"].create(
            {
                "channel_id": self.direct.id,
                "partner_id": self.guest.id,
                "date_from": date_from,
                "date_to": date_to,
                **vals,
            }
        )

    # Imported stays

    def test_imported_event_creates_booking_to_complete(self):
        event = self._event(self.airbnb, date(2098, 1, 10), date(2098, 1, 13))
        booking = event.booking_ids
        self.assertEqual(len(booking), 1)
        self.assertEqual(booking.state, "to_complete")
        self.assertEqual(booking.nights, 3)
        self.assertEqual(booking.display_name, f"{booking.name} - Airbnb - 3 nights")

    def test_owner_event_creates_no_booking(self):
        event = self._event(self.owners, date(2098, 1, 10), date(2098, 1, 13))
        self.assertFalse(event.booking_ids)

    def test_imported_event_changes_are_followed(self):
        event = self._event(self.airbnb, date(2098, 2, 1), date(2098, 2, 4))
        booking = event.booking_ids
        event.write({"date_to": date(2098, 2, 6)})
        self.assertEqual(booking.nights, 5)
        event.state = "cancelled"
        self.assertEqual(booking.state, "cancelled")
        event.state = "active"
        self.assertEqual(booking.state, "to_complete")

    def test_ignored_event_drops_blank_booking(self):
        event = self._event(self.airbnb, date(2098, 3, 1), date(2098, 3, 20))
        event.is_ignored = True
        self.assertFalse(event.booking_ids)
        event.is_ignored = False
        self.assertEqual(len(event.booking_ids), 1)

    def test_completed_booking_survives_ignore(self):
        event = self._event(self.airbnb, date(2098, 3, 1), date(2098, 3, 5))
        event.booking_ids.partner_id = self.guest
        event.is_ignored = True
        self.assertEqual(len(event.booking_ids), 1)

    # Direct bookings

    def test_direct_booking_publishes_its_dates_once_quoted(self):
        booking = self._direct(date(2098, 4, 1), date(2098, 4, 4))
        self.assertFalse(booking.event_id)
        booking.action_set_option()
        self.assertEqual(booking.event_id.channel_id, self.direct)
        self.assertEqual(booking.event_id.state, "active")
        booking.date_to = date(2098, 4, 5)
        self.assertEqual(booking.event_id.date_to, date(2098, 4, 5))
        booking.action_cancel()
        self.assertEqual(booking.event_id.state, "cancelled")

    def test_direct_booking_is_exported_to_platforms(self):
        booking = self._direct(date(2098, 4, 10), date(2098, 4, 12))
        booking.action_confirm()
        exported = [
            (start, end) for _uid, start, end in self.airbnb._pn_ical_export_events()
        ]
        self.assertIn((date(2098, 4, 10), date(2098, 4, 12)), exported)

    def test_overlap_with_a_platform_stay_is_refused(self):
        self._event(self.airbnb, date(2098, 5, 1), date(2098, 5, 5))
        booking = self._direct(date(2098, 5, 4), date(2098, 5, 7))
        with self.assertRaises(UserError):
            booking.action_confirm()

    def test_same_day_turnover_is_accepted(self):
        self._event(self.airbnb, date(2098, 6, 1), date(2098, 6, 5))
        booking = self._direct(date(2098, 6, 5), date(2098, 6, 8))
        booking.action_confirm()
        self.assertEqual(booking.state, "confirmed")

    def test_overlap_with_another_direct_booking_is_refused(self):
        self._direct(date(2098, 7, 1), date(2098, 7, 5)).action_confirm()
        other = self._direct(date(2098, 7, 3), date(2098, 7, 6))
        with self.assertRaises(UserError):
            other.action_confirm()

    def test_ignored_stay_does_not_block(self):
        self._event(self.airbnb, date(2098, 8, 1), date(2098, 8, 30), is_ignored=True)
        booking = self._direct(date(2098, 8, 10), date(2098, 8, 12))
        booking.action_confirm()
        self.assertEqual(booking.state, "confirmed")

    # Quote

    def test_quote_lines_and_deposit(self):
        booking = self._direct(date(2098, 9, 1), date(2098, 9, 4), adults=2)
        booking.price_night = 50
        booking.action_create_quote()
        order = booking.sale_order_id
        self.assertEqual(order.prepayment_percent, 0.3)
        self.assertTrue(order.require_payment)
        quantities = {
            line.product_id.product_tmpl_id: line.product_uom_qty
            for line in order.order_line
        }
        self.assertEqual(quantities[self.env.ref("pn_base.product_night")], 3)
        self.assertNotIn(self.env.ref("pn_base.product_cleaning_fee"), quantities)
        self.assertIn("Cleaning included", order.note)
        self.assertEqual(quantities[self.env.ref("pn_base.product_tourist_tax")], 6)
        # 3 nights at the negotiated price and 6 taxed nights, no cleaning line.
        self.assertEqual(order.amount_total, 150 + 9)
        self.assertEqual(booking.amount_gross, 150)
        self.assertEqual(booking.tourist_tax, 9)

    def test_children_are_not_taxed(self):
        booking = self._direct(date(2098, 9, 10), date(2098, 9, 12), adults=0)
        booking.children = 2
        booking.action_create_quote()
        products = booking.sale_order_id.order_line.product_id.product_tmpl_id
        self.assertNotIn(self.env.ref("pn_base.product_tourist_tax"), products)

    def test_quote_needs_a_guest(self):
        booking = self._direct(date(2098, 9, 20), date(2098, 9, 22))
        booking.partner_id = False
        with self.assertRaises(UserError):
            booking.action_create_quote()

    def test_confirming_the_order_confirms_the_booking(self):
        booking = self._direct(date(2098, 10, 1), date(2098, 10, 3))
        booking.action_create_quote()
        booking.sale_order_id.action_confirm()
        self.assertEqual(booking.state, "confirmed")
        self.assertEqual(booking.event_id.state, "active")

    def test_confirming_the_booking_confirms_the_order(self):
        booking = self._direct(date(2098, 10, 10), date(2098, 10, 12))
        booking.action_create_quote()
        booking.action_confirm()
        self.assertEqual(booking.sale_order_id.state, "sale")

    # Amounts

    def test_profit_is_net_minus_cleaning(self):
        booking = self._event(
            self.airbnb, date(2098, 11, 1), date(2098, 11, 3)
        ).booking_ids
        booking.write({"amount_net": 300, "cleaning_hours": 6})
        self.assertEqual(booking.cleaning_cost, 90)
        self.assertEqual(booking.profit, 210)

    # E-mails

    def test_confirmation_mail_needs_an_email(self):
        booking = self._direct(date(2098, 12, 1), date(2098, 12, 3))
        mails = self.env["mail.mail"].search_count([("subject", "like", booking.name)])
        booking.action_confirm()
        after = self.env["mail.mail"].search_count([("subject", "like", booking.name)])
        self.assertEqual(after, mails + 1)
        self.assertTrue(booking.confirmation_sent)
        other = self._direct(date(2098, 12, 10), date(2098, 12, 12))
        other.partner_id.email = False
        self.assertFalse(other._send_template("pn_booking.mail_template_balance"))

    def test_reminders_are_sent_once(self):
        start = date.today() + timedelta(days=1)
        booking = self._direct(start, start + timedelta(days=2))
        booking.action_confirm()
        subjects = ("Solde de votre séjour", "Votre arrivée")

        def count():
            return sum(
                self.env["mail.mail"].search_count([("subject", "like", subject)])
                for subject in subjects
            )

        before = count()
        self.env["pn.booking"]._cron_send_reminders()
        self.assertEqual(count(), before + 2)
        self.env["pn.booking"]._cron_send_reminders()
        self.assertEqual(count(), before + 2)

    # House and recording studio package

    def test_studio_price_by_length_of_stay(self):
        Booking = self.env["pn.booking"]
        self.assertEqual(Booking._studio_price(2), 375)
        self.assertEqual(Booking._studio_price(3), 500)
        self.assertEqual(Booking._studio_price(4), 625)
        self.assertEqual(Booking._studio_price(7), 1000)
        self.assertEqual(Booking._studio_price(8), 1125)

    def test_studio_prices_can_be_changed(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("pn_booking.studio_base_price", "600")
        params.set_param("pn_booking.studio_night_price", "150")
        self.assertEqual(self.env["pn.booking"]._studio_price(4), 750)

    def test_studio_quote_adds_a_supplement_line(self):
        booking = self._direct(date(2098, 6, 1), date(2098, 6, 4), studio=True)
        booking.action_create_quote()
        order = booking.sale_order_id
        lines = {line.product_id: line for line in order.order_line}
        studio = self.env.ref("pn_base.product_studio").product_variant_id
        night = self.env.ref("pn_base.product_night").product_variant_id
        self.assertEqual(lines[night].product_uom_qty, 3)
        # 3 nights at 100 and a supplement of 200: the package price is 500.
        self.assertEqual(lines[studio].price_unit, 200)
        self.assertEqual(order.amount_total, 500 + 2 * 3 * 1.5)
        self.assertEqual(booking.amount_gross, 500)

    def test_no_studio_no_supplement(self):
        booking = self._direct(date(2098, 6, 1), date(2098, 6, 4))
        booking.action_create_quote()
        studio = self.env.ref("pn_base.product_studio").product_variant_id
        self.assertNotIn(studio, booking.sale_order_id.order_line.product_id)
        self.assertEqual(booking.amount_gross, 300)

    def test_studio_adds_cleaning_hours(self):
        plain = self._direct(date(2098, 6, 1), date(2098, 6, 4))
        studio = self._direct(date(2098, 7, 1), date(2098, 7, 4), studio=True)
        self.assertEqual(studio.cleaning_hours, plain.cleaning_hours + 2)
