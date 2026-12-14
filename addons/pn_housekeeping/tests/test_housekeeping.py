from datetime import date

import psycopg2
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..hooks import post_init_hook


@tagged("post_install", "-at_install")
class TestHousekeeping(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env["hr.employee"].create({"name": "Test Housekeeper"})
        cls.partner = cls.env["res.partner"].create({"name": "Test Housekeeping"})
        params = cls.env["ir.config_parameter"].sudo()
        params.set_param("pn_housekeeping.employee_id", cls.employee.id)
        params.set_param("pn_housekeeping.partner_id", cls.partner.id)
        params.set_param("pn_booking.cleaning_hourly_rate", "15")
        cls.guest = cls.env["res.partner"].create({"name": "Test Guest"})
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.owners = cls.env.ref("pn_channel_ical.channel_owners")

    def _booking(self, date_from, date_to, **vals):
        return self.env["pn.booking"].create(
            {
                "channel_id": self.direct.id,
                "partner_id": self.guest.id,
                "date_from": date_from,
                "date_to": date_to,
                "state": "confirmed",
                **vals,
            }
        )

    def test_confirmed_stay_creates_attendance(self):
        booking = self._booking(date(2098, 3, 1), date(2098, 3, 4))
        self.assertEqual(booking.housekeeping_attendance_id.employee_id, self.employee)
        self.assertEqual(booking.housekeeping_attendance_id.housekeeping_hours, 6)
        self.assertEqual(
            booking.housekeeping_attendance_id.check_in.date(), date(2098, 3, 4)
        )

    def test_cancelled_stay_removes_attendance(self):
        booking = self._booking(date(2098, 3, 10), date(2098, 3, 12))
        booking.action_cancel()
        self.assertFalse(booking.housekeeping_attendance_id)

    def test_hours_change_updates_attendance(self):
        booking = self._booking(date(2098, 3, 20), date(2098, 3, 22))
        booking.cleaning_hours = 4
        self.assertEqual(booking.housekeeping_attendance_id.housekeeping_hours, 4)

    def test_owner_stay_is_two_hours(self):
        booking = self._booking(
            date(2098, 4, 1), date(2098, 4, 3), channel_id=self.owners.id
        )
        self.assertEqual(booking.cleaning_hours, 2)
        self.assertEqual(booking.housekeeping_attendance_id.housekeeping_hours, 2)

    def test_contiguous_stay_of_the_same_guest_is_not_cleaned(self):
        first = self._booking(date(2098, 5, 1), date(2098, 5, 3))
        self.assertTrue(first.housekeeping_attendance_id)
        self._booking(date(2098, 5, 3), date(2098, 5, 5))
        self.assertFalse(first.housekeeping_attendance_id)

    def test_month_total_and_bill(self):
        self._booking(date(2098, 6, 1), date(2098, 6, 3))
        self._booking(date(2098, 6, 10), date(2098, 6, 12), cleaning_hours=2)
        month = self.env["pn.housekeeping.month"].create(
            {"employee_id": self.employee.id, "month": date(2098, 6, 1)}
        )
        self.assertEqual(month.total_hours, 8)
        self.assertEqual(month.amount, 120)
        month.action_create_bill()
        bill = month.move_id
        self.assertEqual(bill.move_type, "in_invoice")
        self.assertEqual(bill.partner_id, self.partner)
        self.assertEqual(bill.invoice_line_ids.quantity, 8)
        self.assertEqual(bill.invoice_line_ids.price_unit, 15)
        self.assertEqual(month.state, "billed")
        with self.assertRaises(UserError):
            month.action_create_bill()

    def test_month_is_unique(self):
        vals = {"employee_id": self.employee.id, "month": date(2098, 7, 1)}
        self.env["pn.housekeeping.month"].create(vals)
        with self.assertRaises(psycopg2.IntegrityError), self.cr.savepoint():
            self.env["pn.housekeeping.month"].create(vals)

    def test_report_renders(self):
        self._booking(date(2098, 8, 1), date(2098, 8, 3))
        month = self.env["pn.housekeeping.month"].create(
            {"employee_id": self.employee.id, "month": date(2098, 8, 1)}
        )
        html, _ = self.env["ir.actions.report"]._render_qweb_html(
            "pn_housekeeping.report_housekeeping_month", month.ids
        )
        self.assertIn(b"2098-08", html)

    def test_hook_takes_over_the_old_settings(self):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("pn_housekeeping.employee_id", "")
        params.set_param("pn_cesu.employee_id", "42")
        post_init_hook(self.env)
        self.assertEqual(params.get_param("pn_housekeeping.employee_id"), "42")
