from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from ..models import buffer
from ..models.http import ServiceError, UncertainError
from .common import ContentCase


@tagged("post_install", "-at_install")
class TestSocial(ContentCase):
    def setUp(self):
        super().setUp()
        self.create_post = self.mock("buffer.create_post", return_value="buffer-1")
        self.mock("buffer.find_channel", side_effect=lambda key, network: network)
        self.status = self.mock("buffer.post_status", return_value={})
        self.post = self.env["blog.post"].create(
            {
                "name": "Test article",
                "blog_id": self.blog.id,
                "pn_social_ids": [
                    fields.Command.create({"network": "facebook", "text": "Hello"}),
                    fields.Command.create({"network": "instagram", "text": "Hi"}),
                ],
            }
        )
        self.facebook, self.instagram = self.post.pn_social_ids.sorted("network")

    def _send(self):
        self.env["pn.social.post"]._cron_send()

    def test_nothing_before_publication(self):
        self._send()
        self.create_post.assert_not_called()

    def test_publish_sends_once(self):
        self.post.website_publish_button()
        self.assertEqual(self.facebook.state, "queued")
        self._send()
        self._send()
        self.assertEqual(self.create_post.call_count, 2)
        texts = {c.args[2]: c.args[3] for c in self.create_post.call_args_list}
        self.assertIn(self.post.website_url, texts["facebook"])
        self.assertEqual(texts["instagram"], "Hi")
        self.assertEqual(self.facebook.state, "sent")
        # Publishing again does not post again.
        self.post.is_published = False
        self.post.is_published = True
        self._send()
        self.assertEqual(self.create_post.call_count, 2)

    def test_unpublished_in_time(self):
        self.post.action_pn_publish()
        self.post.is_published = False
        self.assertEqual(self.facebook.state, "draft")
        self._send()
        self.create_post.assert_not_called()

    def test_future_article_waits(self):
        self.post.post_date = fields.Datetime.now() + timedelta(days=2)
        self.post.is_published = True
        self._send()
        self.create_post.assert_not_called()
        self.assertEqual(self.facebook.state, "queued")

    def test_error_then_retry(self):
        mails = self.mails()
        self.create_post.side_effect = ServiceError("Buffer: refused")
        self.post.is_published = True
        self._send()
        self.assertEqual(self.facebook.state, "error")
        self.assertEqual(self.facebook.error, "Buffer: refused")
        self.assertTrue(self.mails() - mails)
        self._send()
        self.assertEqual(self.create_post.call_count, 2)
        self.create_post.side_effect = None
        self.facebook.action_retry()
        self._send()
        self.assertEqual(self.facebook.state, "sent")
        self.assertEqual(self.instagram.state, "error")

    def test_uncertain_and_interrupted_are_never_sent_again(self):
        self.create_post.side_effect = UncertainError("Buffer: ReadTimeout")
        self.post.is_published = True
        self._send()
        self.assertIn("Check on Buffer", self.facebook.error)
        self.create_post.reset_mock()
        self.instagram.state = "sending"
        self._send()
        self.assertEqual(self.instagram.state, "error")
        self.create_post.assert_not_called()

    def test_status(self):
        self.post.is_published = True
        self.status.return_value = {"externalLink": "https://social.example.org/1"}
        self._send()
        self.assertEqual(self.facebook.state, "published")
        self.assertEqual(self.facebook.link, "https://social.example.org/1")


@tagged("post_install", "-at_install")
class TestBuffer(ContentCase):
    def test_one_channel_per_network(self):
        channels = [
            {"id": "c1", "name": "Page", "service": "facebook"},
            {"id": "c2", "name": "Insta", "service": "instagram"},
        ]
        call = self.mock("buffer.call")

        def answer(*args, **kwargs):
            if "organizations" in kwargs["json"]["query"]:
                return {"data": {"account": {"organizations": [{"id": "o1"}]}}}
            return {"data": {"channels": channels}}

        call.side_effect = answer
        self.assertEqual(buffer.find_channel("key", "facebook"), "c1")
        channels.append({"id": "c3", "name": "Other", "service": "facebook"})
        with self.assertRaises(ServiceError):
            buffer.find_channel("key", "facebook")

    def test_refusal(self):
        self.mock(
            "buffer.call",
            return_value={"data": {"createPost": {"message": "Too long"}}},
        )
        with self.assertRaisesRegex(ServiceError, "Too long"):
            buffer.create_post("key", "c1", "facebook", "Hello", False)
