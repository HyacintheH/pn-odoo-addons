from datetime import timedelta

import requests
from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from ..models import commons, gemini, http, pages
from ..models.http import ServiceError
from .common import (
    AGENDA,
    ARTICLE,
    EVENT,
    PHOTO_PAGE,
    ContentCase,
    commons_answer,
    jpeg,
    site,
    steps,
)


@tagged("post_install", "-at_install")
class TestArticle(ContentCase, HttpCase):
    def setUp(self):
        super().setUp()
        self.posts = self.env["blog.post"].search([])
        urls = {"urls": [EVENT, "https://elsewhere.example.com/x"]}
        self.gemini = self.mock(
            "gemini.call",
            side_effect=[steps(urls), steps(ARTICLE)],
        )
        self.fetch = self.mock("pages.fetch", side_effect=site)
        self.commons = self.mock("commons.call", return_value=commons_answer())
        self.mock("commons._download", return_value=jpeg())

    def _generate(self):
        self.env["blog.blog"]._cron_weekly_article()
        return self.env["blog.post"].search([]) - self.posts

    def test_draft(self):
        mails = self.mails()
        post = self._generate().with_context(lang="fr_FR")
        self.assertEqual(post.name, ARTICLE["title"])
        self.assertFalse(post.is_published)
        self.assertEqual(post.website_meta_title, ARTICLE["seo_title"])
        self.assertGreater(post.pn_word_count, 400)
        self.assertIn("&lt;script&gt;", post.content)
        self.assertNotIn("<script>", post.content)
        self.assertTrue(post.pn_photo)
        self.assertIn("/pn_photo/", post.cover_properties)
        self.assertEqual(
            post.pn_photo_credit, "Test Author, CC BY 4.0, via Wikimedia Commons"
        )
        self.assertEqual(post.pn_photo_page, PHOTO_PAGE)
        self.assertEqual(set(post.pn_social_ids.mapped("network")), {"facebook"})
        self.assertEqual(set(post.pn_social_ids.mapped("state")), {"draft"})
        self.assertIn("never-read", post.pn_notes)
        self.assertIn(EVENT, post.pn_notes)
        self.assertTrue(self.mails() - mails)

    def test_only_pages_of_the_sources(self):
        self._generate()
        listing, article = (
            c.kwargs["json"]["input"] for c in self.gemini.call_args_list
        )
        self.assertIn(AGENDA, listing)
        self.assertNotIn("not-secure", listing)
        self.assertIn(EVENT, article)
        self.assertIn("Samedi 15 h", article)
        self.assertNotIn("Menu", article)
        self.assertNotIn("elsewhere", article)

    def test_nothing_read_nothing_written(self):
        mails = self.mails()
        self.fetch.side_effect = ServiceError("HTTP 403")
        self.assertFalse(self._generate())
        self.assertTrue(self.mails() - mails)

    def test_photo_licence(self):
        for licence in ("CC BY-SA 4.0", "CC BY-NC 2.0", "Fair use", ""):
            with self.subTest(licence=licence):
                self.gemini.side_effect = [
                    steps({"urls": [EVENT]}),
                    steps(ARTICLE),
                ]
                self.commons.return_value = commons_answer(licence)
                post = self._generate()
                self.posts |= post
                self.assertTrue(post)
                self.assertFalse(post.pn_photo)

    def test_availability(self):
        """Gemini gets the free periods, and nothing about the guests."""
        self.env["pn.channel.event"].search([]).is_ignored = True
        channel = self.env["pn.channel"].search([], limit=1)
        channel = channel or self.env["pn.channel"].create({"name": "Test"})
        today = fields.Date.context_today(self.env["blog.blog"])
        first, last = today + timedelta(days=5), today + timedelta(days=12)
        self.env["pn.channel.event"].create(
            [
                {"channel_id": channel.id, "date_from": first, "date_to": last},
                {
                    "channel_id": channel.id,
                    "date_from": last + timedelta(days=1),
                    "date_to": last + timedelta(days=100),
                },
            ]
        )
        free = f"du {today:%d/%m/%Y} au {first:%d/%m/%Y}"
        self.assertEqual(self.blog._pn_free_periods(), [free])
        post = self._generate()
        for request in self.gemini.call_args_list:
            self.assertIn(free, request.kwargs["json"]["input"])
        self.assertIn(free, post.pn_notes)

    def test_generic_photo(self):
        empty = {"query": {"pages": {}}}
        self.commons.side_effect = lambda *args, **kwargs: (
            commons_answer()
            if commons.FALLBACK in kwargs["params"]["gsrsearch"]
            else empty
        )
        post = self._generate()
        self.assertTrue(post.pn_photo)
        self.assertIn("générique", post.pn_notes)

    def test_without_key(self):
        self.params.set_param("pn_content.gemini_api_key", False)
        self.assertFalse(self._generate())
        self.gemini.assert_not_called()
        with self.assertRaises(UserError):
            self.env["blog.post"].action_pn_generate()

    def test_public_page(self):
        post = self._generate()
        self.assertNotEqual(self.url_open(post.website_url).status_code, 200)
        post.is_published = True
        page = self.url_open(post.website_url)
        self.assertEqual(page.status_code, 200)
        self.assertIn("Test Author", page.text)
        self.assertNotIn("never-read", page.text)
        image = self.url_open(post._pn_photo_path())
        self.assertEqual(image.headers["Content-Type"], "image/jpeg")


@tagged("post_install", "-at_install")
class TestHttp(ContentCase):
    def test_errors_do_not_hold_the_key(self):
        self.mock("pages.fetch", side_effect=site)
        request = self.mock("http.requests.request")
        request.side_effect = requests.ReadTimeout("test-gemini")
        with self.assertRaises(http.UncertainError) as caught:
            gemini.write_article("test-gemini", "model", "brief", [AGENDA])
        self.assertNotIn("test-gemini", str(caught.exception))

    def test_links_stay_on_the_sources(self):
        body = (
            b'<a href="/agenda/a/#top">A</a><a href="https://elsewhere.example.com/">B'
            b'</a><a href="http://agenda.example.org/c">C</a>'
        )
        found = pages.links(body, AGENDA, {"agenda.example.org"})
        self.assertEqual(found, [("https://agenda.example.org/agenda/a/", "A")])

    def test_redirect_cannot_leave_the_sources(self):
        get = self.mock("pages.requests.get")
        response = get.return_value.__enter__.return_value
        response.is_redirect = True
        response.headers = {"location": "https://internal.example.com/"}
        with self.assertRaises(ServiceError):
            pages.fetch(AGENDA, {"agenda.example.org"})
        get.assert_called_once()
