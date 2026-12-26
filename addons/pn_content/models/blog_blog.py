import base64
import logging
from datetime import timedelta

from markupsafe import Markup
from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import file_open

from . import commons, gemini, pages
from .http import ServiceError

_logger = logging.getLogger(__name__)
DEFAULT_MODEL = "gemini-3.8-flash"
MIN_WORDS = 400
HOUSE_PHOTO = "pn_website/static/src/img/hero-garden.jpg"
RECENT_ARTICLES = 12
AVAILABILITY_WEEKS = 8
MIN_NIGHTS = 2


DEFAULT_SOURCES = """https://www.ornetourisme.com/agenda/
https://www.cu-alencon.fr/agenda/
https://www.haras-national-du-pin.com/"""
DEFAULT_BRIEF = """Tu écris l'article de blog hebdomadaire de Pause Normande, une maison de
vacances à Sées (Orne) : 3 chambres, 6 personnes et 1 bébé au maximum.

Choisis UN sujet principal pour les 3 prochaines semaines, à Sées ou autour
(Alençon, Argentan, Carrouges, Haras du Pin, Bagnoles-de-l'Orne) : un événement
ou, à défaut, un lieu à visiter. Un événement n'est retenu que si sa page donne
ses dates et ses heures.

Écris en français un article de 450 à 550 mots, chaleureux et concret : lieux,
dates et heures de chaque séance, tarifs, réservation. Il doit rester utile aux
voyageurs après l'événement. Pas de généralités, pas de mises en garde répétées,
aucune remarque sur ta méthode. N'invente rien : ni distance, ni durée de
trajet, ni horaire absents des pages.
Le post Facebook annonce le même sujet, dates comprises."""


def _texts(value):
    """Non-empty strings of a list given by the model."""
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


class BlogBlog(models.Model):
    _inherit = "blog.blog"

    pn_brief = fields.Text(
        string="Brief for Gemini",
        groups="website.group_website_designer",
        help="Instructions followed every week to write the draft.",
    )
    pn_sources = fields.Text(
        string="Source pages",
        groups="website.group_website_designer",
        help="Official agenda pages (https), one per line. The article only uses "
        "pages of these sites.",
    )

    @api.model
    def _pn_set_defaults(self):
        """First brief and sources: never replace the ones of the user."""
        blog = self.env.ref("website_blog.blog_blog_1", raise_if_not_found=False)
        if blog and not blog.pn_brief:
            blog.pn_brief = DEFAULT_BRIEF
        if blog and not blog.pn_sources:
            blog.pn_sources = DEFAULT_SOURCES

    @api.model
    def _pn_param(self, name):
        params = self.env["ir.config_parameter"].sudo()
        return params.get_param(f"pn_content.{name}")

    @api.model
    def _pn_generate_now(self):
        if not self._pn_param("gemini_api_key"):
            raise UserError(self.env._("The Gemini API key is missing."))
        self.env.ref("pn_content.cron_weekly_article").sudo()._trigger()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "info",
                "message": self.env._(
                    "The draft is being written. You will get an e-mail in a few "
                    "minutes."
                ),
            },
        }

    @api.model
    def _cron_weekly_article(self):
        """Write the draft of the week. Nothing happens until a key is set."""
        if not self._pn_param("gemini_api_key"):
            _logger.info("No Gemini API key: no draft written")
            return
        # A scheduled action has no language: use the one of its user.
        self.with_context(lang=self.env.user.lang)._pn_weekly_article()

    @api.model
    def _pn_weekly_article(self):
        blog = self.env.ref("website_blog.blog_blog_1")
        try:
            post = blog._pn_write_draft()
        except ServiceError as exc:
            _logger.warning("Weekly article: %s", exc)
            self._pn_mail(self.env._("The weekly article failed"), str(exc))
            return
        post._pn_notify(
            self.env._("Article to review"),
            self.env._("The draft “%s” is ready.", post.name),
        )

    def _pn_prompt(self):
        self.ensure_one()
        posts = self.env["blog.post"].search(
            [("blog_id", "=", self.id)], limit=RECENT_ARTICLES
        )
        titles = "\n".join(f"- {post.name}" for post in posts) or "- aucun"
        today = fields.Date.context_today(self)
        return (
            f"{self.pn_brief}\n\nDate du jour : {today:%d/%m/%Y}.\n"
            f"Articles déjà écrits, à ne pas répéter :\n{titles}\n\n"
            f"{self._pn_availability_rule()}"
        )

    @api.model
    def _pn_free_periods(self):
        """Periods that can still be booked: dates only, nothing about the guests."""
        today = fields.Date.context_today(self)
        end = today + timedelta(weeks=AVAILABILITY_WEEKS)
        events = (
            self.env["pn.channel.event"]
            .sudo()
            .search(
                [
                    ("state", "=", "active"),
                    ("is_ignored", "=", False),
                    ("date_to", ">", today),
                    ("date_from", "<", end),
                ],
                order="date_from",
            )
        )
        free, start = [], today
        for event in events:
            if (event.date_from - start).days >= MIN_NIGHTS:
                free.append((start, event.date_from))
            start = max(start, event.date_to)
        if (end - start).days >= MIN_NIGHTS:
            free.append((start, end))
        return [f"du {first:%d/%m/%Y} au {last:%d/%m/%Y}" for first, last in free]

    @api.model
    def _pn_availability_rule(self):
        periods = "\n".join(f"- {p}" for p in self._pn_free_periods()) or "- aucune"
        return (
            f"Périodes où la maison est encore libre dans les {AVAILABILITY_WEEKS} "
            f"prochaines semaines (arrivée, départ) :\n{periods}\n"
            "En dehors de ces périodes, la maison est déjà louée. À intérêt égal, "
            "préfère un sujet dont les dates tombent dans une période libre. Si les "
            "dates du sujet n'y tombent pas, ni l'article ni le post Facebook ne "
            "proposent de séjourner ou de réserver à ces dates : présente une idée de "
            "sortie pour les habitants et les voyageurs déjà sur place, et ne parle "
            "de la maison que pour un prochain séjour. Ne publie jamais la liste des "
            "périodes libres ou louées."
        )

    def _pn_write_draft(self):
        self.ensure_one()
        # The texts are in French, the default language of the site.
        blog = self.with_context(lang="fr_FR") if self._pn_has_french() else self
        sources = [
            line.strip()
            for line in (blog.pn_sources or "").splitlines()
            if pages.host(line.strip())
        ]
        if not blog.pn_brief or not sources:
            raise ServiceError(self.env._("The brief or the source pages are empty."))
        answer, read = gemini.write_article(
            self._pn_param("gemini_api_key"),
            self._pn_param("gemini_model") or DEFAULT_MODEL,
            blog._pn_prompt(),
            sources,
        )
        content = blog._pn_content(answer)
        title = str(answer.get("title") or "").strip()
        if not title or not content:
            raise ServiceError("Gemini: the article is empty")
        photo, photo_note = blog._pn_find_photo(answer)
        values = {
            "blog_id": blog.id,
            "name": title,
            "subtitle": str(answer.get("subtitle") or ""),
            "content": content,
            "website_meta_title": str(answer.get("seo_title") or title),
            "website_meta_description": str(answer.get("seo_description") or ""),
            "author_id": self.env.company.partner_id.id,
            "is_published": False,
            "pn_social_ids": [
                fields.Command.create(
                    {"network": network, "text": str(answer[network]).strip()}
                )
                for network in ("facebook",)
                if str(answer.get(network) or "").strip()
            ],
        }
        values |= {
            "pn_photo": base64.b64encode(photo["image"]),
            "pn_photo_credit": photo["credit"],
            "pn_photo_page": photo["page"],
        }
        post = blog.env["blog.post"].create(values)
        post.pn_notes = blog._pn_notes(answer, read, post.pn_word_count, photo_note)
        return post

    def _pn_has_french(self):
        return bool(self.env["res.lang"]._get_data(code="fr_FR"))

    @api.model
    def _pn_content(self, answer):
        """HTML of the article. The texts of the model are always escaped."""
        content = Markup()
        sections = answer.get("sections")
        for section in sections if isinstance(sections, list) else []:
            if not isinstance(section, dict):
                continue
            paragraphs = _texts(section.get("paragraphs"))
            heading = str(section.get("heading") or "").strip()
            if heading and paragraphs:
                content += Markup("<h2>%s</h2>") % heading
            for paragraph in paragraphs:
                content += Markup("<p>%s</p>") % paragraph
        if not content:
            return ""
        return (
            Markup('<section class="s_text_block pt32 pb32"><div class="container">')
            + content
            + Markup("</div></section>")
        )

    @api.model
    def _pn_find_photo(self, answer):
        """A free photo of the subject, else the photo of the house."""
        searches = _texts(answer.get("photo_searches"))[:3]
        try:
            photo = commons.find_photo(searches)
            error = self.env._("No free photo found (%s).", ", ".join(searches))
        except ServiceError as exc:
            photo, error = None, str(exc)
        if photo:
            return photo, self.env._("Check that the photo shows the subject.")
        with file_open(HOUSE_PHOTO, "rb") as file:
            photo = {"image": file.read(), "credit": False, "page": False}
        return photo, f"{error} {self.env._('Photo of the house used instead.')}"

    @api.model
    def _pn_notes(self, answer, read, words, photo_note):
        warnings = _texts(answer.get("checks"))
        if words < MIN_WORDS:
            warnings.insert(0, self.env._("Short article: %s words.", words))
        warnings.insert(0, photo_note)
        free = ", ".join(self._pn_free_periods()) or "-"
        warnings.append(self.env._("House still free: %s", free))
        read_urls = {url.rstrip("/") for url in read}
        for url in _texts(answer.get("sources")):
            if url.rstrip("/") not in read_urls:
                warnings.append(self.env._("Source quoted but not read: %s", url))
        items = Markup().join(Markup("<li>%s</li>") % text for text in warnings)
        links = Markup().join(
            Markup('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>')
            % (url, url)
            for url in read
            if pages.host(url)
        )
        return Markup("<p><b>%s</b></p><ul>%s</ul><p><b>%s</b></p><ul>%s</ul>") % (
            self.env._("To check"),
            items,
            self.env._("Pages read by Gemini"),
            links,
        )

    @api.model
    def _pn_mail(self, subject, message, url=None):
        """Alert the administrator, who reviews the articles."""
        user = self.env.ref("base.user_admin")
        if not user.email:
            return
        body = Markup("<p>%s</p>") % message
        if url:
            body += Markup('<p><a href="%s">%s</a></p>') % (url, url)
        self.env["mail.mail"].sudo().create(
            {
                "subject": subject,
                "body_html": body,
                "email_from": self.env.company.email_formatted or user.email_formatted,
                "email_to": user.email,
            }
        )
        # Do not wait for the hourly run of the e-mail queue.
        self.env.ref("mail.ir_cron_mail_scheduler_action").sudo()._trigger()
