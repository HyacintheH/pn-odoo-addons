import json
import re

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged

from ..hooks import PAGE_META, enable_english

PAGES = [
    "/",
    "/a-propos",
    "/activites",
    "/week-end-normandie",
    "/alencon",
    "/le-perche",
    "/mont-saint-michel",
    "/studio-enregistrement-musique-normandie",
    "/faq",
    "/reserver",
    "/mentions-legales",
    "/conditions-de-location",
    "/confidentialite",
]


@tagged("post_install", "-at_install")
class TestWebsite(HttpCase):  # pylint: disable=too-many-public-methods
    def test_pages_are_public(self):
        for path in PAGES:
            with self.subTest(path=path):
                response = self.url_open(path)
                self.assertEqual(response.status_code, 200)

    def test_old_contact_page_redirects(self):
        response = self.url_open("/contact", allow_redirects=False)
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.headers["Location"].endswith("/contactus"))

    def test_home_has_structured_data(self):
        body = self.url_open("/").text
        self.assertIn("LodgingBusiness", body)

    def test_home_shows_the_three_star_classification(self):
        body = self.url_open("/").text
        self.assertIn("pn-hero-stars", body)
        self.assertEqual(body.count("fa fa-star"), 3)
        self.assertIn("three-star furnished tourist accommodation", body)

    def test_reviews_extracts_without_widget(self):
        body = self.url_open("/a-propos").text
        self.assertNotIn("elfsightcdn", body)
        self.assertIn("pn-review", body)

    def test_reviews_widget_replaces_extracts_when_configured(self):
        self.env.company.write(
            {"pn_reviews_widget_id": "1a2b3c4d-0000-4000-8000-123456789abc"}
        )
        self.env.flush_all()
        body = self.url_open("/a-propos").text
        self.assertIn("elfsight-app-1a2b3c4d-0000-4000-8000-123456789abc", body)
        self.assertIn("elfsightcdn.com/platform.js", body)
        self.assertNotIn("pn-review", body)

    def test_reviews_widget_id_is_validated(self):
        with self.assertRaises(ValidationError):
            self.env.company.pn_reviews_widget_id = '"><script>x</script>'

    def test_privacy_and_legal_pages_name_the_reviews_widget(self):
        self.env.company.write(
            {"pn_reviews_widget_id": "1a2b3c4d-0000-4000-8000-123456789abc"}
        )
        self.env.flush_all()
        privacy = self.url_open("/confidentialite").text
        self.assertIn("provided by Elfsight", privacy)
        legal = self.url_open("/mentions-legales").text
        self.assertIn("Elfsight, Inc.", legal)

    def test_privacy_and_legal_pages_silent_without_widget(self):
        self.assertNotIn("Elfsight", self.url_open("/confidentialite").text)
        self.assertNotIn("Elfsight", self.url_open("/mentions-legales").text)

    def test_home_shows_the_official_labels(self):
        body = self.url_open("/").text
        self.assertIn("logo-meuble-tourisme-3-etoiles.png", body)
        self.assertIn("logo-ancv-cheque-vacances.jpg", body)
        names = ("logo-meuble-tourisme-3-etoiles.png", "logo-ancv-cheque-vacances.jpg")
        for name in names:
            image = self.url_open(f"/pn_website/static/src/img/{name}")
            self.assertEqual(image.status_code, 200)

    def test_legal_notice_reads_the_company(self):
        company = self.env.company
        company.write({"name": "Test Company", "pn_registration_number": "TEST-123"})
        body = self.url_open("/mentions-legales").text
        self.assertIn("Test Company", body)
        self.assertIn("TEST-123", body)

    def test_menu_has_the_sections(self):
        body = self.url_open("/").text
        for path in ("/a-propos", "/activites", "/faq", "/reserver"):
            self.assertIn(f'href="{path}"', body)

    def test_cookie_notice_is_on(self):
        self.assertTrue(self.env.ref("website.default_website").cookies_bar)

    def test_sitemap(self):
        self.assertEqual(self.url_open("/sitemap.xml").status_code, 200)

    def test_footer_links_to_the_legal_pages(self):
        body = self.url_open("/").text
        for path in (
            "/mentions-legales",
            "/conditions-de-location",
            "/confidentialite",
        ):
            self.assertIn(f'href="{path}"', body)

    def test_images_and_styles_are_served(self):
        body = self.url_open("/").text
        self.assertIn("/pn_website/static/src/img/hero-garden.jpg", body)
        self.assertEqual(
            self.url_open("/pn_website/static/src/img/hero-garden.jpg").status_code, 200
        )
        css = re.findall(r'href="([^"]*web\.assets_frontend[^"]*\.css[^"]*)"', body)
        self.assertTrue(css)
        response = self.url_open(css[0])
        self.assertEqual(response.status_code, 200)
        self.assertIn("pn-hero", response.text)
        for path in PAGES:
            for src in set(
                re.findall(
                    r"/pn_website/static/src/img/[\w.-]+", self.url_open(path).text
                )
            ):
                with self.subTest(path=path, src=src):
                    image = self.url_open(src)
                    self.assertEqual(image.status_code, 200)
                    self.assertTrue(image.headers["Content-Type"].startswith("image/"))

    def test_default_footer_and_signin_are_hidden(self):
        body = self.url_open("/").text
        self.assertNotIn("Powered by", body)
        self.assertNotIn("Company name", body)
        self.assertNotIn("Nom de l", body)

    def test_no_placeholder_phone_and_no_public_email(self):
        website = self.env.ref("website.default_website")
        website.company_id.email = "owner@example.test"
        for url in ("/", "/contactus", "/mentions-legales"):
            with self.subTest(url=url):
                body = self.url_open(url).text
                self.assertNotIn("555-555", body)
                self.assertNotIn("yourcompany", body)
                self.assertNotIn("Fake Buena", body)
                self.assertNotIn("mailto:", body)
                # the contact form keeps its recipient in a hidden field
                if url != "/contactus":
                    self.assertNotIn("owner@example.test", body)
        self.assertIn("/contactus", self.url_open("/mentions-legales").text)

    def test_legal_notice_names_the_host(self):
        body = self.url_open("/mentions-legales").text
        self.assertIn("Hetzner Online GmbH", body)

    def test_server_information_page_is_not_public(self):
        self.assertEqual(self.url_open("/website/info").status_code, 404)
        self.assertNotIn("/website/info", self.url_open("/sitemap.xml").text)

    def test_share_image_is_full_size_for_both_networks(self):
        body = self.url_open("/").text
        self.assertRegex(body, r'og:image" content="[^"]*hero-garden.jpg')
        self.assertRegex(body, r'twitter:image" content="[^"]*hero-garden.jpg')

    def test_content_sections_are_present(self):
        home = self.url_open("/").text
        self.assertIn("Our services", home)
        about = self.url_open("/a-propos").text
        self.assertIn("pn-equipment", about)
        self.assertIn("pn-review", about)
        faq = self.url_open("/faq").text
        self.assertIn("What are your rates?", faq)
        self.assertIn("Where to find us", self.url_open("/contactus").text)

    def test_social_links_only_when_set(self):
        website = self.env.ref("website.default_website")
        website.write({"social_facebook": False, "social_instagram": False})
        body = self.url_open("/").text
        self.assertNotIn("https://facebook.example/test", body)
        website.write({"social_facebook": "https://facebook.example/test"})
        body = self.url_open("/").text
        self.assertIn("https://facebook.example/test", body)

    def test_pages_have_their_own_description(self):
        # The default Odoo description must not be left on the public pages.
        described = PAGES + ["/contactus"]
        for path in described:
            with self.subTest(path=path):
                html = self.url_open(path).text
                match = re.search(r'<meta name="description" content="([^"]*)"', html)
                self.assertTrue(match, "no description")
                text = match.group(1)
                self.assertNotIn("homepage of the website", text)
                self.assertTrue(60 <= len(text) <= 160, len(text))

    def test_descriptions_are_unique(self):
        found = []
        for path in PAGES + ["/contactus"]:
            html = self.url_open(path).text
            found.append(
                re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
            )
        self.assertEqual(len(found), len(set(found)))

    def test_structured_data_is_valid_and_complete(self):
        html = self.url_open("/").text
        match = re.search(
            r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
        )
        self.assertTrue(match)
        data = json.loads(match.group(1))
        company = self.env.company
        self.assertEqual(data["@type"], "LodgingBusiness")
        self.assertEqual(data["name"], company.name)
        self.assertTrue(data["url"].startswith("http"))
        self.assertTrue(data["image"].startswith("http"))

    def test_social_share_image_is_set(self):
        self.assertTrue(self.env["website"].search([]).social_default_image)

    def test_every_public_page_has_seo_texts_in_both_languages(self):
        for path in [*PAGES, "/contactus"]:
            with self.subTest(path=path):
                self.assertIn(path, PAGE_META)
                for values in PAGE_META[path].values():
                    self.assertTrue(values["website_meta_title"])
                    self.assertLessEqual(len(values["website_meta_description"]), 160)

    def test_activities_photos_are_served_and_credited(self):
        body = self.url_open("/activites").text
        for image in ("roche-d-oetre", "carrouges", "saint-ceneri", "rabodanges"):
            path = f"/pn_website/static/src/img/{image}.webp"
            with self.subTest(image=image):
                self.assertIn(path, body)
                response = self.url_open(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content[:4], b"RIFF")
                self.assertEqual(response.content[8:12], b"WEBP")
        self.assertIn("Photo credits", body)
        self.assertEqual(body.count("creativecommons.org/licenses/by-sa/"), 4)

    def test_contact_form_goes_to_the_bookings_mailbox(self):
        page = self.url_open("/contactus").text
        signature = re.search(
            r'value="([^"]+)"[^>]*name="website_form_signature"'
            r'|name="website_form_signature"[^>]*value="([^"]+)"',
            page,
        )
        self.assertTrue(signature)
        response = self.url_open(
            "/website/form/mail.mail",
            data={
                "name": "Jane Example",
                "email_from": "jane@example.test",
                "subject": "A question about the house",
                "body_html": "Is it free in May?",
                "email_to": "reservation@pausenormande.fr",
                "website_form_signature": signature.group(1) or signature.group(2),
            },
        )
        self.assertTrue(response.json().get("id"))
        mail = self.env["mail.mail"].sudo().browse(response.json()["id"])
        self.assertEqual(mail.email_to, "reservation@pausenormande.fr")

    def test_contact_links_follow_the_company_phone(self):
        website = self.env.ref("website.default_website")
        cases = {
            "+33 1 99 00 00 00": "33199000000",
            "01 99 00 00 00": "33199000000",
            "0033 1 99 00 00 00": "33199000000",
        }
        for phone, expected in cases.items():
            with self.subTest(phone=phone):
                website.company_id.phone = phone
                contact = website.pn_contact()
                self.assertEqual(contact["tel"], f"tel:+{expected}")
                self.assertEqual(contact["whatsapp"], f"https://wa.me/{expected}")
        website.company_id.phone = False
        self.assertEqual(website.pn_contact(), {})

    def test_quick_contact_and_direct_booking_are_on_the_pages(self):
        website = self.env.ref("website.default_website")
        website.company_id.phone = "+33 1 99 00 00 00"
        home = self.url_open("/").text
        self.assertIn("pn-direct", home)
        self.assertIn("Why book direct?", home)
        self.assertIn("pn-hero-note", home)
        for path in ("/", "/contactus"):
            with self.subTest(path=path):
                body = self.url_open(path).text
                self.assertIn("tel:+33199000000", body)
                self.assertIn("https://wa.me/33199000000", body)

    def test_english_can_be_enabled_next_to_french(self):
        enable_english(self.env)
        website = self.env.ref("website.default_website")
        self.assertIn("en_US", website.language_ids.mapped("code"))
        body = self.url_open("/week-end-normandie").text
        self.assertIn("A weekend in Normandy", body)

    def test_header_button_leads_to_the_booking(self):
        page = self.url_open("/").text
        buttons = re.findall(r'<a [^>]*href="([^"]*)"[^>]*btn_cta', page)
        self.assertTrue(buttons)
        self.assertTrue(all(href.endswith("/reserver") for href in buttons), buttons)

    def test_studio_seo(self):
        home = self.url_open("/").text
        self.assertIn('href="/studio-enregistrement-musique-normandie"', home)
        page = self.url_open("/studio-enregistrement-musique-normandie").text
        block = page.split('<script type="application/ld+json">')[1]
        data = json.loads(block.split("</script>")[0])
        self.assertEqual(data["@type"], "LodgingBusiness")
        self.assertTrue(
            data["url"].endswith("/studio-enregistrement-musique-normandie")
        )
        self.assertIn("Vocal booth", [a["name"] for a in data["amenityFeature"]])
        self.assertNotIn("rock wool", page)
