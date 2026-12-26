import requests
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from ..models import gemini, http
from .common import (
    AGENDA,
    ARTICLE,
    EVENT,
    PHOTO_PAGE,
    ContentCase,
    commons_answer,
    jpeg,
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
            side_effect=[steps(urls, [AGENDA]), steps(ARTICLE, [EVENT])],
        )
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
        self.assertNotIn("elsewhere", article)

    def test_nothing_read_nothing_written(self):
        mails = self.mails()
        self.gemini.side_effect = [steps({"urls": [EVENT]}, [AGENDA], "error")]
        self.assertFalse(self._generate())
        self.assertTrue(self.mails() - mails)

    def test_photo_licence(self):
        for licence in ("CC BY-SA 4.0", "CC BY-NC 2.0", "Fair use", ""):
            with self.subTest(licence=licence):
                self.gemini.side_effect = [
                    steps({"urls": [EVENT]}, [AGENDA]),
                    steps(ARTICLE, [EVENT]),
                ]
                self.commons.return_value = commons_answer(licence)
                post = self._generate()
                self.posts |= post
                self.assertTrue(post)
                self.assertFalse(post.pn_photo)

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
        request = self.mock("http.requests.request")
        request.side_effect = requests.ReadTimeout("test-gemini")
        with self.assertRaises(http.UncertainError) as caught:
            gemini.write_article("test-gemini", "model", "brief", [AGENDA])
        self.assertNotIn("test-gemini", str(caught.exception))

    def test_report_of_unread_pages(self):
        page = "https://agenda.example.org/event/"
        failed = {"status": "error", "url": page}
        read_steps = [{"type": "url_context_result", "result": [failed]}]
        self.assertEqual(gemini._read_report(read_steps, [page]), f"error {page}")
        report = gemini._read_report([{"type": "model_output"}], [page])
        self.assertIn("not used", report)
        self.assertIn(page, report)
