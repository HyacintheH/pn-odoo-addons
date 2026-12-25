from datetime import timedelta

from odoo import Command, fields
from odoo.http import Request
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestStaffNotifications(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "1")
        cls.env.ref("pn_base.product_night").list_price = 100
        group = cls.env.ref("pn_channel_ical.group_notified")
        cls.staff = cls.env["res.users"].create(
            {
                "name": "Notified User",
                "login": "notified@example.test",
                "email": "notified@example.test",
                "group_ids": [Command.set(group.ids)],
            }
        )

    def _post(self):
        self.authenticate(None, None)
        today = fields.Date.today()
        data = {
            "csrf_token": Request.csrf_token(self),
            "date_from": str(today + timedelta(days=60)),
            "date_to": str(today + timedelta(days=63)),
            "adults": "2",
            "children": "0",
            "first_name": "Test",
            "last_name": "Guest",
            "email": "guest@example.test",
            "terms": "1",
        }
        return self.url_open("/reserver/submit", data=data, allow_redirects=False)

    def _mails(self):
        return self.env["mail.mail"].search([("email_to", "=", self.staff.email)])

    def test_staff_is_told_about_a_website_booking(self):
        self._post()
        mails = self._mails()
        self.assertEqual(len(mails), 1)
        self.assertIn("New booking request", mails.subject)
        self.assertIn("Test Guest", mails.body_html)
        self.assertNotIn("guest@example.test", mails.body_html)

    def test_staff_is_told_when_the_deposit_is_paid(self):
        self._post()
        booking = self.env["pn.booking"].search(
            [("partner_id.email", "=", "guest@example.test")]
        )
        booking.action_confirm()
        subjects = self._mails().mapped("subject")
        self.assertEqual(len(subjects), 2)
        self.assertTrue(any("Booking confirmed" in subject for subject in subjects))
