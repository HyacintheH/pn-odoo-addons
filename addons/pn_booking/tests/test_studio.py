from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestStudioPackage(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.guest = cls.env["res.partner"].create(
            {"name": "Test Guest", "email": "guest@example.test"}
        )
        cls.env.ref("pn_base.product_night").list_price = 100
        cls.env.ref("pn_base.product_tourist_tax").list_price = 1.5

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
