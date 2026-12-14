import importlib.util
import pathlib
from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestForecast(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.owners = cls.env.ref("pn_channel_ical.channel_owners")
        cls.guest = cls.env["res.partner"].create({"name": "Test Guest"})
        cls.platform = cls.env["res.partner"].create({"name": "Test Platform"})
        cls.airbnb.write(
            {
                "partner_id": cls.platform.id,
                "commission_rate": 15.0,
                "tourist_tax_by_platform": True,
            }
        )
        cls.env.ref("pn_base.product_night").list_price = 100
        cls.env.ref("pn_base.product_tourist_tax").list_price = 1.5

    def _booking(
        self, channel=None, start=date(2098, 5, 10), end=date(2098, 5, 12), **vals
    ):
        channel = channel or self.direct
        return self.env["pn.booking"].create(
            {
                "channel_id": channel.id,
                "partner_id": self.guest.id,
                "date_from": start,
                "date_to": end,
                "state": "confirmed",
                **vals,
            }
        )

    def _amounts(self, invoice):
        lines = invoice.invoice_line_ids
        tax = self.env.ref("pn_base.product_tourist_tax").product_variant_id
        return (
            sum(
                lines.filtered(lambda line: line.product_id != tax).mapped(
                    "price_subtotal"
                )
            ),
            sum(
                lines.filtered(lambda line: line.product_id == tax).mapped(
                    "price_subtotal"
                )
            ),
        )

    def test_confirmed_booking_gets_a_forecast_invoice(self):
        booking = self._booking(adults=2)
        invoice = booking.invoice_id
        self.assertTrue(invoice.pn_forecast)
        self.assertEqual(invoice.state, "draft")
        self.assertEqual(invoice.partner_id, self.guest)
        self.assertEqual(invoice.invoice_date, date(2098, 5, 12))
        # 2 nights at the default price, tourist tax of 2 adults over 2 nights.
        self.assertEqual(self._amounts(invoice), (200, 6))
        self.assertIn("estimate", invoice.invoice_line_ids[0].name)

    def test_known_amount_is_used_without_estimate(self):
        booking = self._booking(amount_gross=250, tourist_tax=4)
        self.assertEqual(self._amounts(booking.invoice_id), (250, 4))
        self.assertNotIn("estimate", booking.invoice_id.invoice_line_ids[0].name)

    def test_platform_is_invoiced_without_tourist_tax(self):
        booking = self._booking(self.airbnb, amount_gross=180, tourist_tax=3)
        invoice = booking.invoice_id
        self.assertEqual(invoice.partner_id, self.platform)
        self.assertEqual(self._amounts(invoice), (180, 0))

    def test_estimate_uses_the_channel_average_price(self):
        self._booking(
            self.airbnb,
            date(2098, 1, 10),
            date(2098, 1, 12),
            amount_gross=300,
            amount_net=250,
        )
        self.assertEqual(self.airbnb._average_night_price(), 150)
        booking = self._booking(self.airbnb, date(2098, 2, 1), date(2098, 2, 3))
        self.assertEqual(self._amounts(booking.invoice_id), (300, 0))

    def test_forecast_follows_the_booking(self):
        booking = self._booking(amount_gross=200)
        invoice = booking.invoice_id
        booking.write({"amount_gross": 260, "date_to": date(2098, 5, 13)})
        self.assertEqual(booking.invoice_id, invoice)
        self.assertEqual(self._amounts(invoice)[0], 260)
        self.assertEqual(invoice.invoice_date, date(2098, 5, 13))

    def test_cancelled_booking_loses_its_forecast(self):
        booking = self._booking()
        invoice = booking.invoice_id
        booking.action_cancel()
        self.assertFalse(booking.invoice_id)
        self.assertFalse(invoice.exists())
        booking.action_draft()
        booking.action_confirm()
        self.assertTrue(booking.invoice_id.pn_forecast)

    def test_posting_clears_the_forecast_flag_and_freezes_it(self):
        booking = self._booking(amount_gross=200)
        invoice = booking.invoice_id
        invoice.action_post()
        self.assertFalse(invoice.pn_forecast)
        booking.write({"amount_gross": 500})
        self.assertEqual(booking.invoice_id, invoice)
        self.assertEqual(self._amounts(invoice)[0], 200)

    def test_owner_stay_has_no_forecast(self):
        owner = self.env["pn.booking"].create(
            {
                "channel_id": self.owners.id,
                "date_from": date(2098, 6, 1),
                "date_to": date(2098, 6, 3),
                "state": "confirmed",
            }
        )
        self.assertFalse(owner.invoice_id)

    def test_refresh_creates_the_missing_forecasts(self):
        booking = self._booking()
        booking.invoice_id.unlink()
        self.assertFalse(booking.invoice_id)
        self.env["pn.booking"].forecast_refresh()
        self.assertTrue(booking.invoice_id.pn_forecast)

    def test_deleting_the_booking_deletes_its_forecast(self):
        booking = self._booking()
        invoice = booking.invoice_id
        booking.unlink()
        self.assertFalse(invoice.exists())

    def test_migration_links_the_invoices_by_reference(self):
        booking = self._booking(amount_gross=100)
        booking.invoice_id.unlink()
        move = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.platform.id,
                "invoice_date": date(2098, 5, 12),
                "ref": f"{booking.name} - Booking 1234567890",
                "invoice_line_ids": [
                    (0, 0, {"name": "Nights", "quantity": 1, "price_unit": 100})
                ],
            }
        )
        path = (
            pathlib.Path(__file__).parents[1]
            / "migrations/19.0.1.2.0/post-migration.py"
        )
        spec = importlib.util.spec_from_file_location("pn_booking_migration", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, None)
        self.assertEqual(booking.invoice_id, move)
        self.assertEqual(booking.platform_ref, "1234567890")
