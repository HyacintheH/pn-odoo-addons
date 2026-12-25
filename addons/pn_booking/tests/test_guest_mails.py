from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestGuestMails(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.today = fields.Date.today()
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.guest = cls.env["res.partner"].create(
            {"name": "Camille Testeur", "email": "guest@example.test", "lang": "fr_FR"}
        )
        cls.cohost = cls.env["res.partner"].create(
            {"name": "Alex Hote", "phone": "+33 1 99 00 00 00"}
        )
        cls.env.company.write(
            {
                "street": "1 rue des Exemples",
                "zip": "00000",
                "city": "Testville",
                "pn_key_box_code": "1234",
                "pn_cohost_id": cls.cohost.id,
                "pn_mail_signature": "Signataire",
            }
        )

    def _booking(self, start_in, nights=2, adults=3):
        start = self.today + timedelta(days=start_in)
        return self.env["pn.booking"].create(
            {
                "channel_id": self.direct.id,
                "partner_id": self.guest.id,
                "date_from": start,
                "date_to": start + timedelta(days=nights),
                "adults": adults,
            }
        )

    def _mails(self, subject):
        return self.env["mail.mail"].search([("subject", "like", subject)])

    def _send_cron(self):
        self.env["pn.booking"]._cron_send_guest_mails()

    def test_first_mail_is_short_when_the_arrival_is_far(self):
        booking = self._booking(40)
        booking.action_confirm()
        mails = self._mails(booking.name)
        self.assertEqual(len(mails), 1)
        body = mails.body_html
        # Without a first name the full name is used: nothing is guessed.
        self.assertIn("Bonjour Camille Testeur,", body)
        self.assertIn("a bien été prise en compte", body)
        self.assertIn("Signataire", body)
        self.assertNotIn("Testville", body)
        self.assertFalse(booking.arrival_mail_sent)

    def test_first_name_greets_the_guest(self):
        self.guest.pn_first_name = "Camille"
        booking = self._booking(40)
        booking.action_confirm()
        self.assertIn("Bonjour Camille,", self._mails(booking.name).body_html)

    def test_late_booking_gets_one_single_mail(self):
        booking = self._booking(3, adults=5)
        booking.action_confirm()
        mails = self._mails(booking.name)
        self.assertEqual(len(mails), 1)
        body = mails.body_html
        self.assertIn("1 rue des Exemples, 00000 Testville", body)
        self.assertIn("les 5 adultes", body)
        self.assertIn("Alex", body)
        self.assertIn("+33 1 99 00 00 00", body)
        self.assertTrue(booking.arrival_mail_sent)
        # The mail of the week before does not come on top of it.
        self._send_cron()
        self.assertFalse(self._mails("approche"))

    def test_preparation_mail_a_week_before(self):
        booking = self._booking(20)
        booking.action_confirm()
        self._send_cron()
        self.assertFalse(self._mails("approche"))
        booking.write(
            {
                "date_from": self.today + timedelta(days=7),
                "date_to": self.today + timedelta(days=9),
            }
        )
        self._send_cron()
        mails = self._mails("approche")
        self.assertEqual(len(mails), 1)
        self.assertIn("trois chambres", mails.body_html)
        self._send_cron()
        self.assertEqual(len(self._mails("approche")), 1)

    def test_keys_mail_the_evening_before(self):
        booking = self._booking(1)
        booking.action_confirm()
        self._send_cron()
        mails = self._mails("Votre arrivée à Sées")
        self.assertEqual(len(mails), 1)
        self.assertIn("1234", mails.body_html)
        self.assertIn("pour demain", mails.body_html)
        self.assertTrue(booking.keys_mail_sent)

    def test_keys_are_not_sent_without_a_code(self):
        self.env.company.pn_key_box_code = False
        booking = self._booking(1)
        booking.action_confirm()
        self._send_cron()
        self.assertFalse(self._mails("Votre arrivée à Sées"))
        self.assertFalse(booking.keys_mail_sent)

    def test_thanks_mail_after_the_stay(self):
        booking = self._booking(-2, nights=2)
        booking.action_confirm()
        self._send_cron()
        mails = self._mails("Votre séjour à Sées")
        self.assertEqual(len(mails), 1)
        self.assertIn("agréable séjour", mails.body_html)
        self.assertNotIn("laisser un avis", mails.body_html)
        self._send_cron()
        self.assertEqual(len(self._mails("Votre séjour à Sées")), 1)

    def test_thanks_mail_gives_the_review_page(self):
        self.env.company.pn_review_url = "https://example.test/avis"
        booking = self._booking(-2, nights=2)
        booking.action_confirm()
        self._send_cron()
        mails = self._mails("Votre séjour à Sées")
        self.assertIn("https://example.test/avis", mails.body_html)

    def test_review_page_must_be_https(self):
        with self.assertRaises(ValidationError):
            self.env.company.pn_review_url = "http://example.test/avis"

    def test_no_mail_for_a_past_booking_entered_afterwards(self):
        booking = self._booking(-20)
        booking.action_confirm()
        self.assertFalse(self._mails(booking.name))

    def test_key_code_has_four_digits(self):
        with self.assertRaises(ValidationError):
            self.env.company.pn_key_box_code = "12a"

    def test_the_guest_language_picks_the_mail(self):
        cases = {
            "de_DE": "Ihre Buchung ist bei uns eingegangen",
            "nl_NL": "Uw boeking is goed ontvangen",
            "en_US": "Your booking is confirmed",
            "it_IT": "La tua prenotazione",
            "es_ES": "Su reserva ha quedado registrada",
            "zh_CN": "我们已收到您的预订",
        }
        for number, (code, text) in enumerate(cases.items()):
            with self.subTest(code=code):
                self.env["res.lang"]._activate_lang(code)
                self.guest.lang = code
                booking = self._booking(40 + 5 * number)
                booking.action_confirm()
                self.assertIn(text, self._mails(booking.name).body_html)

    def test_every_mail_renders_in_every_language(self):
        booking = self._booking(3)
        for name in ("booked", "booked_late", "prepare", "keys", "thanks"):
            for code in ("en", "de", "nl", "it", "es", "zh"):
                with self.subTest(name=name, code=code):
                    template = self.env.ref(f"pn_booking.mail_template_{name}_{code}")
                    mail_id = template.send_mail(booking.id)
                    body = self.env["mail.mail"].browse(mail_id).body_html
                    self.assertIn("Camille Testeur", body)
