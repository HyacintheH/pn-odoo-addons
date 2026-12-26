import io
import json
from unittest.mock import patch

from odoo.tests import TransactionCase
from PIL import Image

AGENDA = "https://agenda.example.org/agenda/"
EVENT = "https://agenda.example.org/agenda/horse-show/"
PHOTO_PAGE = "https://commons.wikimedia.org/wiki/File:Test.jpg"


def jpeg():
    stream = io.BytesIO()
    Image.new("RGB", (1200, 900), "green").save(stream, "JPEG")
    return stream.getvalue()


def steps(answer, read=(), status="success"):
    """Answer of the Interactions API."""
    return {
        "status": "completed",
        "steps": [
            {
                "type": "url_context_result",
                "result": [{"url": url, "status": status} for url in read],
            },
            {
                "type": "model_output",
                "content": [
                    {"type": "text", "text": f"```json\n{json.dumps(answer)}\n```"}
                ],
            },
        ],
    }


ARTICLE = {
    "title": "Une journée au manège",
    "subtitle": "Spectacle <b>équestre</b>",
    "seo_title": "Spectacle équestre près de Sées",
    "seo_description": "Dates et horaires.",
    "sections": [
        {"heading": "Le spectacle", "paragraphs": ["mot " * 400, "<script>x</script>"]}
    ],
    "facebook": "Rendez-vous au manège",
    "instagram": "Au manège #Orne",
    "photo_searches": ["manège"],
    "sources": [EVENT, "https://agenda.example.org/never-read/"],
    "checks": ["Vérifier le tarif"],
}


def commons_answer(licence="CC BY 4.0"):
    return {
        "query": {
            "pages": {
                "1": {
                    "index": 1,
                    "imageinfo": [
                        {
                            "mime": "image/jpeg",
                            "width": 1200,
                            "height": 900,
                            "url": "https://upload.wikimedia.org/test.jpg",
                            "descriptionurl": PHOTO_PAGE,
                            "extmetadata": {
                                "LicenseShortName": {"value": licence},
                                "Artist": {"value": "<a href='#'>Test Author</a>"},
                            },
                        }
                    ],
                }
            }
        }
    }


class ContentCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("fr_FR")
        cls.blog = cls.env.ref("website_blog.blog_blog_1")
        cls.blog.pn_sources = f"{AGENDA}\nhttp://not-secure.example.org/"
        cls.params = cls.env["ir.config_parameter"].sudo()
        cls.params.set_param("pn_content.gemini_api_key", "test-gemini")
        cls.params.set_param("pn_content.buffer_api_key", "test-buffer")
        for user in cls.env["pn.channel.event"]._notified_users():
            user.email = "test@example.com"
        # A test cannot commit.
        cls.startClassPatcher(
            patch.object(
                cls.env.registry["ir.cron"], "_commit_progress", return_value=1000
            )
        )

    def mock(self, name, **kwargs):
        patcher = patch(f"odoo.addons.pn_content.models.{name}", **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def mails(self):
        return self.env["mail.mail"].search([])
