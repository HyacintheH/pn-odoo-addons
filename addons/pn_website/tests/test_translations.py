import re

from odoo.tests import HttpCase, tagged

from ..hooks import (
    EXTRA_LANGUAGES,
    PAGE_META,
    enable_extra_languages,
    set_pages_meta,
)

# The same in every language: names (places, brands, languages, licences) and
# the sample company of a test database.
SAME_EVERYWHERE = re.compile(
    "Pause Normande|Sées|Airbnb|Booking|Abritel|Hetzner|Elfsight|Carrouges|Céneri"
    "|Rabodanges|Mont-Saint-Michel|Yamaha|Creative Commons|Wikimedia|Roche|RustiK"
    "|Lena Normane|Martin Gal|Kévin Bodé"
    "|My Company|CC BY|English \\(US\\)|Español|Français|Alençon|Haras national|Le Mans"
)


def _texts(html):
    """The pieces of text of a page that are long enough to be sentences."""
    html = re.sub(r"(?s)<(script|style|svg)\b.*?</\1>|<!--.*?-->", "", html)
    pieces = (" ".join(piece.split()) for piece in re.split(r"<[^>]+>", html))
    return {
        piece
        for piece in pieces
        if len(re.findall(r"[A-Za-z]{2,}", piece)) >= 2
        and not SAME_EVERYWHERE.search(piece)
    }


@tagged("post_install", "-at_install")
class TestTranslations(HttpCase):
    def setUp(self):
        super().setUp()
        self.env["res.lang"]._activate_lang("fr_FR")
        enable_extra_languages(self.env)
        modules = self.env["ir.module.module"]
        modules.search([("state", "=", "installed")])._update_translations(["fr_FR"])
        modules.search(
            [("name", "in", ["pn_booking", "pn_website"])]
        )._update_translations(["fr_FR", *EXTRA_LANGUAGES], overwrite=True)
        website = self.env.ref("website.default_website")
        for code in ("fr_FR", "en_US"):
            website.language_ids |= self.env["res.lang"]._activate_lang(code)
        set_pages_meta(self.env)
        self.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "1")

    def _url_code(self, code):
        return self.env["res.lang"].search([("code", "=", code)]).url_code

    def test_no_english_left_on_the_pages(self):
        for url in [*PAGE_META, "/contactus-thank-you"]:
            english = _texts(self.url_open(f"/{self._url_code('en_US')}{url}").text)
            for code in ("fr_FR", *EXTRA_LANGUAGES):
                with self.subTest(url=url, code=code):
                    page = self.url_open(f"/{self._url_code(code)}{url}").text
                    self.assertEqual(sorted(english & _texts(page)), [])
                    self.assertNotIn("Fake Buena Vista", page)

    def test_the_quote_is_in_the_language_of_the_guest(self):
        cases = {
            "de_DE": ("Übernachtung", "Kurtaxe", "Ihr Aufenthalt"),
            "es_ES": ("Noche", "Tasa turística", "Su estancia"),
            "zh_CN": ("住宿", "旅游税", "您的住宿"),
        }
        self.env.ref("pn_base.product_tourist_tax").list_price = 1.5
        for number, (code, expected) in enumerate(cases.items()):
            with self.subTest(code=code):
                guest = self.env["res.partner"].create(
                    {"name": "Test Guest", "lang": code}
                )
                booking = self.env["pn.booking"].create(
                    {
                        "partner_id": guest.id,
                        "date_from": f"2098-0{number + 3}-10",
                        "date_to": f"2098-0{number + 3}-12",
                    }
                )
                booking.action_create_quote()
                order = booking.sale_order_id
                names = " ".join(order.order_line.mapped("name"))
                html = self.env["ir.actions.report"]._render_qweb_html(
                    "sale.action_report_saleorder", order.ids
                )[0]
                self.assertIn(expected[0], names)
                self.assertIn(expected[1], names)
                self.assertIn(expected[2], html.decode())
                self.assertNotIn("Cleaning included", str(order.note))

    def test_legal_mention_in_every_language(self):
        company = self.env.company
        for code, expected in (
            ("fr_FR", "TVA non applicable"),
            ("de_DE", "Keine Mehrwertsteuer"),
            ("en_US", "VAT not applicable"),
            ("zh_CN", "不适用增值税"),
        ):
            with self.subTest(code=code):
                terms = company.with_context(lang=code).invoice_terms
                self.assertIn(expected, str(terms))

    def test_quote_mail_follows_the_guest(self):
        template = self.env.ref("sale.email_template_edi_sale")
        self.assertEqual(template.lang, "{{ object.partner_id.lang }}")
        self.assertIn("Ihr Angebot", template.with_context(lang="de_DE").subject)
        self.assertIn("Your quote", template.with_context(lang="en_US").subject)
        self.assertIn("Votre devis", template.with_context(lang="fr_FR").subject)
        body = template.with_context(lang="es_ES").body_html
        self.assertIn("Adjuntamos su presupuesto", body)
