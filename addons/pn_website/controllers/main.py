import re
from datetime import date

from dateutil.relativedelta import relativedelta
from odoo import fields, http
from odoo.addons.website.controllers.main import Website
from odoo.exceptions import UserError
from odoo.http import request
from werkzeug.exceptions import NotFound

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _param(name, default):
    value = request.env["ir.config_parameter"].sudo().get_param(f"pn_website.{name}")
    try:
        return int(value) if value else default
    except ValueError:
        return default


def _is_open():
    return _param("booking_open", 0) == 1


def _parse_date(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


class PnWebsiteBooking(http.Controller):
    def _stay_error(self, date_from, date_to, adults, children):
        """Code of the first rule broken by this stay, or None."""
        Booking = request.env["pn.booking"]
        today = fields.Date.context_today(Booking)
        if not date_from or not date_to or date_from < today or date_to <= date_from:
            return "dates"
        if date_to > today + relativedelta(months=_param("horizon_months", 18)):
            return "dates"
        if (date_to - date_from).days < _param("min_nights", 2):
            return "nights"
        if adults < 1 or children < 0 or adults + children > _param("max_guests", 6):
            return "guests"
        if Booking._conflicting_events(date_from, date_to):
            return "unavailable"
        return None

    @staticmethod
    def _guest_names(post):
        """First name and full name typed on the booking form."""
        first = (post.get("first_name") or "").strip()
        last = (post.get("last_name") or "").strip()
        return first, f"{first} {last}".strip()

    @staticmethod
    def _int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _busy_ranges():
        """Occupied dates only: no source, no name."""
        today = fields.Date.context_today(request.env["pn.booking"])
        events = (
            request.env["pn.channel.event"]
            .sudo()
            .search(
                [
                    ("state", "=", "active"),
                    ("is_ignored", "=", False),
                    ("date_to", ">=", today),
                ],
                order="date_from",
            )
        )
        return [{"from": str(e.date_from), "to": str(e.date_to)} for e in events]

    @http.route("/pn/availability", type="http", auth="public", methods=["GET"])
    def availability(self):
        if not _is_open():
            raise NotFound()
        return request.make_json_response(
            {
                "busy": self._busy_ranges(),
                "min_nights": _param("min_nights", 2),
                "max_guests": _param("max_guests", 6),
            }
        )

    @http.route("/pn/calendar", type="http", auth="public", methods=["GET"])
    def calendar(self):
        """Dates already taken, for the booking page (staff can preview it)."""
        if not _is_open() and not request.env.user._is_internal():
            raise NotFound()
        return request.make_json_response({"busy": self._busy_ranges()})

    @http.route("/pn/quote", type="http", auth="public", methods=["GET"])
    def quote(self, date_from=None, date_to=None, adults="2", children="0", **kw):
        if not _is_open():
            raise NotFound()
        start, end = _parse_date(date_from), _parse_date(date_to)
        n_adults, n_children = self._int(adults), self._int(children)
        error = self._stay_error(start, end, n_adults, n_children)
        if error:
            return request.make_json_response({"error": error})
        quote = request.env["pn.booking"]._web_quote(
            start, end, n_adults, studio=kw.get("studio") == "1"
        )
        return request.make_json_response(quote)

    @http.route(
        "/reserver/submit",
        type="http",
        auth="public",
        methods=["POST"],
        website=True,
        sitemap=False,
    )
    def submit(self, **post):  # pylint: disable=too-many-return-statements
        if not _is_open():
            raise NotFound()
        if post.get("website_url"):  # honeypot, hidden from people
            return request.redirect("/reserver?error=spam")
        start, end = (
            _parse_date(post.get("date_from")),
            _parse_date(post.get("date_to")),
        )
        adults, children = (
            self._int(post.get("adults")),
            self._int(post.get("children")),
        )
        first, name = self._guest_names(post)
        email = (post.get("email") or "").strip().lower()
        if not first or name == first or not EMAIL_RE.match(email):
            return request.redirect("/reserver?error=invalid")
        if not post.get("terms"):
            return request.redirect("/reserver?error=terms")
        error = self._stay_error(start, end, adults, children)
        if error:
            return request.redirect(f"/reserver?error={error}")
        Booking = request.env["pn.booking"].sudo()
        pending = Booking.search_count(
            [("state", "=", "option"), ("partner_id.email_normalized", "=", email)]
        )
        if pending:
            return request.redirect("/reserver?error=pending")
        partner = (
            request.env["res.partner"]
            .sudo()
            .search([("email_normalized", "=", email)], limit=1)
        )
        if not partner:
            partner = (
                request.env["res.partner"]
                .sudo()
                .create(
                    {
                        "name": name,
                        "pn_first_name": first,
                        "email": email,
                        "phone": (post.get("phone") or "").strip()[:40],
                        "lang": request.lang.code,
                    }
                )
            )
        # The guest reads everything in the language of this visit.
        partner.lang = request.lang.code
        if not partner.pn_first_name:
            partner.pn_first_name = first
        try:
            with request.env.cr.savepoint():
                booking = Booking.create(
                    {
                        "partner_id": partner.id,
                        "date_from": start,
                        "date_to": end,
                        "adults": adults,
                        "children": children,
                        "studio": post.get("studio") == "1",
                    }
                )
                booking.action_create_quote()
                booking.sale_order_id.require_signature = False
                booking.action_set_option()
                booking._hold()
        except UserError:
            return request.redirect("/reserver?error=unavailable")
        return request.redirect(booking.sale_order_id.get_portal_url())


class PnWebsite(Website):
    @http.route(sitemap=False)
    def website_info(self, **kwargs):
        """Version and apps of the server: for administrators only."""
        if not request.env.user.has_group("base.group_system"):
            raise NotFound()
        return super().website_info(**kwargs)
