from odoo.tests import HttpCase, tagged

from ..hooks import EXTRA_LANGUAGES, PAGE_META, enable_extra_languages


@tagged("post_install", "-at_install")
class TestLanguages(HttpCase):
    def test_extra_languages_are_offered(self):
        enable_extra_languages(self.env)
        website = self.env.ref("website.default_website")
        codes = website.language_ids.mapped("code")
        for code in EXTRA_LANGUAGES:
            self.assertIn(code, codes)
        self.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "1")
        texts = {
            "de_DE": "Ihr Vorname",
            "nl_NL": "Uw voornaam",
            "it_IT": "Il tuo nome",
            "es_ES": "Su nombre",
            "zh_CN": "您的名字",
        }
        for code, text in texts.items():
            with self.subTest(code=code):
                lang = self.env["res.lang"].search([("code", "=", code)])
                prefix = lang.url_code
                page = self.url_open(f"/{prefix}/reserver").text
                self.assertIn(text, page)

    def test_every_page_has_seo_texts_in_every_language(self):
        for url, languages in PAGE_META.items():
            with self.subTest(url=url):
                self.assertEqual(set(languages), {"en_US", "fr_FR", *EXTRA_LANGUAGES})
                for values in languages.values():
                    self.assertLessEqual(len(values["website_meta_description"]), 160)
