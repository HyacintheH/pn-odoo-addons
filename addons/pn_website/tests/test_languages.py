from odoo.tests import HttpCase, tagged

from ..hooks import PAGE_META, enable_german_dutch


@tagged("post_install", "-at_install")
class TestLanguages(HttpCase):
    def test_german_and_dutch_are_offered(self):
        enable_german_dutch(self.env)
        website = self.env.ref("website.default_website")
        codes = website.language_ids.mapped("code")
        self.assertIn("de_DE", codes)
        self.assertIn("nl_NL", codes)
        self.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "1")
        for prefix, text in (("de", "Ihr Vorname"), ("nl", "Uw voornaam")):
            with self.subTest(prefix=prefix):
                page = self.url_open(f"/{prefix}/reserver").text
                self.assertIn(text, page)

    def test_every_page_has_seo_texts_in_four_languages(self):
        for url, languages in PAGE_META.items():
            with self.subTest(url=url):
                self.assertEqual(set(languages), {"en_US", "fr_FR", "de_DE", "nl_NL"})
