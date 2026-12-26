import base64
import json
import re

from odoo import api, fields, models
from odoo.tools.image import image_process

DESIGNER = "website.group_website_designer"


class BlogPost(models.Model):
    _inherit = "blog.post"

    pn_photo = fields.Image(string="Photo", max_width=1920, max_height=1920)
    pn_photo_credit = fields.Char(string="Photo credit")
    pn_photo_page = fields.Char(string="Photo page")
    pn_notes = fields.Html(
        string="To check before publishing", groups=DESIGNER, copy=False
    )
    pn_word_count = fields.Integer(
        string="Words", compute="_compute_pn_word_count", groups=DESIGNER
    )
    pn_social_ids = fields.One2many(
        "pn.social.post", "post_id", string="Social networks", groups=DESIGNER
    )

    @api.depends("content")
    def _compute_pn_word_count(self):
        for post in self:
            text = re.sub(r"<[^>]+>", " ", post.content or "")
            post.pn_word_count = len(text.split())

    def _pn_photo_path(self):
        self.ensure_one()
        if not self.pn_photo:
            return False
        unique = int(self.write_date.timestamp())
        return f"/web/image/blog.post/{self.id}/pn_photo/photo.jpg?unique={unique}"

    def _pn_set_cover(self):
        """The photo is the cover of the article."""
        for post in self.filtered("pn_photo"):
            post.cover_properties = json.dumps(
                {
                    "background-image": f"url('{post._pn_photo_path()}')",
                    "background_color_class": "o_cc3",
                    "opacity": "0.2",
                    "resize_class": "o_half_screen_height o_record_has_cover",
                }
            )

    @api.model
    def _pn_as_jpeg(self, vals):
        """Social networks expect JPEG."""
        if vals.get("pn_photo"):
            source = base64.b64decode(vals["pn_photo"])
            image = image_process(source, size=(1920, 1920), output_format="JPEG")
            vals = {**vals, "pn_photo": base64.b64encode(image)}
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        posts = super().create([self._pn_as_jpeg(vals) for vals in vals_list])
        posts._pn_set_cover()
        posts.filtered("is_published")._pn_queue_social()
        return posts

    def write(self, vals):
        before = self.filtered("is_published")
        result = super().write(self._pn_as_jpeg(vals))
        if vals.get("pn_photo"):
            self._pn_set_cover()
        published = self.filtered("is_published")
        (published - before)._pn_queue_social()
        self._pn_unqueue_social(before - published)
        return result

    def _pn_queue_social(self):
        socials = self.sudo().pn_social_ids
        socials.filtered(lambda s: s.state == "draft")._queue()

    @api.model
    def _pn_unqueue_social(self, posts):
        socials = posts.sudo().pn_social_ids
        socials.filtered(lambda s: s.state == "queued").write({"state": "draft"})

    def action_pn_publish(self):
        self.ensure_one()
        self.write({"is_published": True})

    def action_pn_generate(self):
        """Run the weekly job now, in the background."""
        return self.env["blog.blog"]._pn_generate_now()

    def _pn_notify(self, subject, message):
        """Note on the article and e-mail to the notified users."""
        for post in self:
            note = f"{subject}: {message}"
            post.message_post(body=note, subtype_xmlid="mail.mt_note")
            url = f"{post.get_base_url()}/odoo/pn-articles/{post.id}"
            self.env["blog.blog"]._pn_mail(subject, message, url)
