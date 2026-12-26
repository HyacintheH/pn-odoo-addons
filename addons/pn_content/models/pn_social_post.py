import logging

from odoo import api, fields, models

from . import buffer
from .http import ServiceError, UncertainError

_logger = logging.getLogger(__name__)
NETWORKS = [("facebook", "Facebook")]


class PnSocialPost(models.Model):
    _name = "pn.social.post"
    _description = "Social network post of an article"
    _order = "network, id"

    post_id = fields.Many2one(
        "blog.post", string="Article", required=True, index=True, ondelete="cascade"
    )
    network = fields.Selection(NETWORKS, required=True)
    text = fields.Text(required=True)
    state = fields.Selection(
        [
            ("draft", "With the article"),
            ("queued", "Waiting"),
            ("sending", "Sending"),
            ("sent", "Handed to Buffer"),
            ("published", "Published"),
            ("error", "Error"),
        ],
        default="draft",
        required=True,
        readonly=True,
        copy=False,
    )
    error = fields.Text(readonly=True, copy=False)
    buffer_id = fields.Char(string="Buffer identifier", readonly=True, copy=False)
    link = fields.Char(readonly=True, copy=False)

    _network_uniq = models.Constraint(
        "UNIQUE(post_id, network)", "An article has one post per network."
    )

    def _full_text(self):
        """Text sent: the post, the article, the booking page and the credit."""
        self.ensure_one()
        booking = f"{self.post_id.get_base_url()}/reserver"
        parts = [
            self.text,
            self.post_id.website_absolute_url,
            self.env._("Book: %s", booking),
        ]
        if self.post_id.pn_photo and self.post_id.pn_photo_credit:
            parts.append(f"📷 {self.post_id.pn_photo_credit}")
        return "\n\n".join(parts)

    def _image_url(self):
        self.ensure_one()
        path = self.post_id._pn_photo_path()
        return self.post_id.get_base_url() + path if path else False

    def _queue(self):
        """Send once the article is visible. The network calls run in the cron."""
        if not self:
            return
        self.write({"state": "queued", "error": False})
        cron = self.env.ref("pn_content.cron_social_posts").sudo()
        now = fields.Datetime.now()
        for post in self.post_id:
            cron._trigger(at=max(post.post_date or now, now))

    def action_retry(self):
        self.filtered(lambda s: s.state == "error" and s.post_id.is_published)._queue()

    @api.model
    def _cron_send(self):
        # A scheduled action has no language: use the one of its user.
        self.with_context(lang=self.env.user.lang)._send_ready()

    @api.model
    def _send_ready(self):
        # Only this cron sends: a line still "sending" was interrupted.
        self.search([("state", "=", "sending")])._fail(
            self.env._("Interrupted: check on Buffer before sending again.")
        )
        ready = self.search(
            [
                ("state", "=", "queued"),
                ("post_id.is_published", "=", True),
                ("post_id.post_date", "<=", fields.Datetime.now()),
            ]
        )
        for social in ready:
            social._send()
        self.search([("state", "=", "sent")])._refresh_status()

    def _send(self):
        """The state is committed around the call, never to post twice."""
        self.ensure_one()
        params = self.env["ir.config_parameter"].sudo()
        cron = self.env["ir.cron"]
        self.state = "sending"
        cron._commit_progress()
        try:
            key = params.get_param("pn_content.buffer_api_key")
            if not key:
                raise ServiceError(self.env._("The Buffer API key is missing."))
            channel = params.get_param(f"pn_content.buffer_{self.network}_channel")
            channel = channel or buffer.find_channel(key, self.network)
        except ServiceError as exc:
            self._fail(str(exc))
        else:
            try:
                buffer_id = buffer.create_post(
                    key, channel, self.network, self._full_text(), self._image_url()
                )
            except UncertainError as exc:
                hint = self.env._("Check on Buffer before sending again.")
                self._fail(f"{exc}. {hint}")
            except ServiceError as exc:
                self._fail(str(exc))
            else:
                self.write({"state": "sent", "buffer_id": buffer_id})
        cron._commit_progress(1)

    def _refresh_status(self):
        key = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("pn_content.buffer_api_key")
        )
        for social in self if key else self.browse():
            try:
                status = buffer.post_status(key, social.buffer_id)
            except ServiceError as exc:
                _logger.warning("Status of social post %s: %s", social.id, exc)
                continue
            if status.get("error"):
                social._fail(status["error"].get("message") or "Buffer")
            elif status.get("externalLink"):
                social.write({"state": "published", "link": status["externalLink"]})

    def _fail(self, message):
        for social in self:
            social.write({"state": "error", "error": message})
            network = dict(NETWORKS)[social.network]
            social.post_id._pn_notify(
                self.env._("%(network)s post not sent", network=network), message
            )
