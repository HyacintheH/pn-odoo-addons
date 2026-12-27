import re
from datetime import timedelta

from odoo import fields
from odoo.http import Request
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestBookingFlow(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env["ir.config_parameter"].sudo()
        params.set_param("pn_website.booking_open", "1")
        cls.env.ref("pn_base.product_night").list_price = 100
        cls.env.ref("pn_base.product_tourist_tax").list_price = 1.5
        cls.today = fields.Date.today()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.direct = cls.env.ref("pn_booking.channel_direct")

    def _day(self, offset):
        return self.today + timedelta(days=offset)

    def _quote(self, start, end, adults=2, children=0):
        response = self.url_open(
            f"/pn/quote?date_from={start}&date_to={end}"
            f"&adults={adults}&children={children}"
        )
        return response.json()

    def _post(self, **overrides):
        self.authenticate(None, None)
        data = {
            "csrf_token": Request.csrf_token(self),
            "date_from": str(self._day(60)),
            "date_to": str(self._day(63)),
            "adults": "2",
            "children": "1",
            "first_name": "Test",
            "last_name": "Guest",
            "email": "guest@example.test",
            "terms": "1",
        }
        data.update(overrides)
        return self.url_open("/reserver/submit", data=data, allow_redirects=False)

    # Public endpoints

    def test_availability_shows_dates_only(self):
        self.env["pn.channel.event"].create(
            {
                "channel_id": self.airbnb.id,
                "date_from": self._day(100),
                "date_to": self._day(105),
                "summary": "Reserved by someone",
            }
        )
        body = self.url_open("/pn/availability")
        data = body.json()
        self.assertIn(
            {"from": str(self._day(100)), "to": str(self._day(105))}, data["busy"]
        )
        self.assertNotIn("someone", body.text)
        self.assertNotIn("Airbnb", body.text)

    def test_closed_booking_is_not_found(self):
        self.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "0")
        self.assertEqual(self.url_open("/pn/availability").status_code, 404)
        self.assertEqual(self.url_open("/pn/quote").status_code, 404)
        self.assertEqual(self._post().status_code, 404)

    def test_quote_price(self):
        quote = self._quote(self._day(60), self._day(63), adults=2)
        # 3 nights at 100 and 6 taxed nights at 1.5, cleaning is included.
        self.assertEqual(quote["total"], 309)
        self.assertEqual(quote["deposit"], 92.7)
        self.assertNotIn("cleaning", quote)
        self.assertEqual(quote["tourist_tax"], 9)

    def test_quote_amounts_are_rounded(self):
        self.env.ref("pn_base.product_tourist_tax").list_price = 1.1
        quote = self._quote(self._day(60), self._day(63), adults=2)
        # 6 * 1.1 is 6.6000000000000005 in floating point.
        self.assertEqual(str(quote["tourist_tax"]), "6.6")
        self.assertEqual(str(quote["total"]), "306.6")

    def test_children_are_not_taxed(self):
        quote = self._quote(self._day(60), self._day(62), adults=1, children=3)
        self.assertEqual(quote["tourist_tax"], 3)

    def test_quote_rules(self):
        self.env["pn.channel.event"].create(
            {
                "channel_id": self.airbnb.id,
                "date_from": self._day(100),
                "date_to": self._day(105),
            }
        )
        cases = {
            "nights": (self._day(60), self._day(61), 2, 0),
            "guests": (self._day(60), self._day(63), 4, 3),
            "no adult": (self._day(60), self._day(63), 0, 2),
            "unavailable": (self._day(102), self._day(106), 2, 0),
            "dates": (self._day(-5), self._day(-2), 2, 0),
        }
        for code, (start, end, adults, children) in cases.items():
            with self.subTest(code=code):
                error = self._quote(start, end, adults, children)["error"]
                self.assertEqual(error, "guests" if code == "no adult" else code)
        far = self._quote(self._day(900), self._day(903))
        self.assertEqual(far["error"], "dates")

    def test_same_day_turnover_is_available(self):
        self.env["pn.channel.event"].create(
            {
                "channel_id": self.airbnb.id,
                "date_from": self._day(100),
                "date_to": self._day(105),
            }
        )
        self.assertNotIn("error", self._quote(self._day(105), self._day(108)))

    # Booking

    def test_submit_creates_a_held_booking(self):
        response = self._post()
        self.assertEqual(response.status_code, 303)
        self.assertIn("/my/orders/", response.headers["Location"])
        booking = self.env["pn.booking"].search(
            [("partner_id.email", "=", "guest@example.test")]
        )
        self.assertEqual(len(booking), 1)
        self.assertEqual(booking.state, "option")
        self.assertTrue(booking.hold_until)
        self.assertEqual(booking.event_id.channel_id, self.direct)
        order = booking.sale_order_id
        self.assertTrue(order.require_payment)
        self.assertFalse(order.require_signature)
        self.assertEqual(order.prepayment_percent, 0.3)
        self.assertEqual(booking.children, 1)

    def test_second_request_is_refused_while_one_is_pending(self):
        self._post()
        again = self._post(date_from=str(self._day(70)), date_to=str(self._day(73)))
        self.assertIn("error=pending", again.headers["Location"])

    def test_taken_dates_are_refused(self):
        self._post()
        other = self._post(email="other@example.test")
        self.assertIn("error=unavailable", other.headers["Location"])
        self.assertEqual(
            self.env["pn.booking"].search_count(
                [("partner_id.email", "=", "other@example.test")]
            ),
            0,
        )

    def test_spam_and_bad_input_are_refused(self):
        cases = {
            "spam": {"website_url": "http://spam.example"},
            "invalid": {"email": "not-an-email"},
            "terms": {"terms": ""},
        }
        for code, overrides in cases.items():
            with self.subTest(code=code):
                response = self._post(**overrides)
                self.assertIn(f"error={code}", response.headers["Location"])
        self.assertFalse(
            self.env["pn.booking"].search(
                [("partner_id.email", "=", "guest@example.test")]
            )
        )

    def test_unpaid_hold_is_released(self):
        self._post()
        booking = self.env["pn.booking"].search(
            [("partner_id.email", "=", "guest@example.test")]
        )
        booking.hold_until = fields.Datetime.now() - timedelta(minutes=1)
        self.env["pn.booking"]._cron_release_holds()
        self.assertEqual(booking.state, "cancelled")
        self.assertEqual(booking.sale_order_id.state, "cancel")
        self.assertEqual(booking.event_id.state, "cancelled")
        self.assertNotIn("error", self._quote(self._day(60), self._day(63)))

    def test_paid_booking_is_not_released(self):
        self._post()
        booking = self.env["pn.booking"].search(
            [("partner_id.email", "=", "guest@example.test")]
        )
        booking.sale_order_id.action_confirm()
        booking.hold_until = fields.Datetime.now() - timedelta(minutes=1)
        self.env["pn.booking"]._cron_release_holds()
        self.assertEqual(booking.state, "confirmed")

    def test_calendar_follows_the_booking_opening(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("pn_website.booking_open", "1")
        self.env["pn.channel.event"].create(
            {
                "channel_id": self.airbnb.id,
                "date_from": self._day(100),
                "date_to": self._day(104),
                "summary": "Reserved by someone",
            }
        )
        body = self.url_open("/pn/calendar")
        self.assertEqual(body.status_code, 200)
        self.assertIn(
            {"from": str(self._day(100)), "to": str(self._day(104))},
            body.json()["busy"],
        )
        self.assertNotIn("someone", body.text)
        page = self.url_open("/reserver").text
        self.assertIn("pn_calendar_grid", page)
        params.set_param("pn_website.booking_open", "0")
        self.assertEqual(self.url_open("/pn/calendar").status_code, 404)
        self.assertNotIn("pn_calendar_grid", self.url_open("/reserver").text)
        self.authenticate("admin", "admin")
        self.assertEqual(self.url_open("/pn/calendar").status_code, 200)
        self.assertIn("pn_calendar_grid", self.url_open("/reserver").text)

    def test_studio_quote(self):
        params = f"date_from={self._day(60)}&date_to={self._day(63)}&adults=2"
        quote = self.url_open(f"/pn/quote?{params}&studio=1").json()
        # The package costs 500 for 3 nights, the tourist tax is added.
        self.assertTrue(quote["studio"])
        self.assertEqual(quote["studio_supplement"], 200)
        self.assertEqual(quote["lodging"], 500)
        self.assertEqual(quote["total"], 509)
        self.assertEqual(quote["deposit"], 152.7)
        plain = self.url_open(f"/pn/quote?{params}").json()
        self.assertFalse(plain["studio"])
        self.assertEqual(plain["total"], 309)

    def test_submit_with_the_studio(self):
        response = self._post(studio="1")
        self.assertEqual(response.status_code, 303)
        booking = self.env["pn.booking"].search(
            [("partner_id.email", "=", "guest@example.test")]
        )
        self.assertTrue(booking.studio)
        self.assertEqual(booking.sale_order_id.amount_total, 500 + 2 * 3 * 1.5)

    def test_booking_form_offers_the_studio(self):
        page = self.url_open("/reserver").text
        self.assertIn("pn_studio", page)

    def test_studio_button_ticks_the_studio(self):
        def ticked(url):
            page = self.url_open(url).text
            return "checked" in re.search(r'<input id="pn_studio"[^>]*>', page)[0]

        studio = self.url_open("/studio-enregistrement-musique-normandie").text
        self.assertEqual(studio.count('href="/reserver?studio=1"'), 2)
        # Both orders: neither page may be served from the cache of the other.
        self.assertFalse(ticked("/reserver"))
        self.assertTrue(ticked("/reserver?studio=1"))
        self.assertFalse(ticked("/reserver"))

    def test_studio_page_shows_the_package(self):
        page = self.url_open("/studio-enregistrement-musique-normandie").text
        self.assertIn("House and studio package", page)
        self.assertIn("500", page)
        self.assertIn("1,000", page)
