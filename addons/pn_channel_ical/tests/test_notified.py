from datetime import date

from odoo import Command
from odoo.tests import TransactionCase, tagged

ALERT = "Double booking detected"


@tagged("post_install", "-at_install")
class TestNotifiedUsers(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.booking = cls.env.ref("pn_channel_ical.channel_booking")
        cls.group = cls.env.ref("pn_channel_ical.group_notified")

    def _overlap(self):
        Event = self.env["pn.channel.event"]
        Event.create(
            {
                "channel_id": self.airbnb.id,
                "date_from": date(2098, 9, 1),
                "date_to": date(2098, 9, 5),
            }
        )
        Event.create(
            {
                "channel_id": self.booking.id,
                "date_from": date(2098, 9, 3),
                "date_to": date(2098, 9, 7),
            }
        )
        Event._detect_overlaps()

    def test_administrator_when_the_group_is_empty(self):
        self.assertFalse(self.group.user_ids)
        users = self.env["pn.channel.event"]._notified_users()
        self.assertEqual(users, self.env.ref("base.user_admin"))

    def test_group_members_get_the_alerts(self):
        user = self.env["res.users"].create(
            {
                "name": "Notified User",
                "login": "notified@example.test",
                "email": "notified@example.test",
                "group_ids": [Command.set(self.group.ids)],
            }
        )
        self._overlap()
        mails = self.env["mail.mail"].search([("subject", "=", ALERT)])
        self.assertEqual(mails.mapped("email_to"), [user.email])
        activities = self.env["mail.activity"].search([("summary", "=", ALERT)])
        self.assertEqual(activities.user_id, user)
