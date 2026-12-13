from werkzeug.exceptions import NotFound
from odoo import http
from odoo.http import request


class PnIcalController(http.Controller):
    @http.route(
        "/pn/ical/<string:token>.ics",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    def export_calendar(self, token, **kwargs):
        channel = (
            request.env["pn.channel"]
            .sudo()
            .search(
                [
                    ("export_token", "=", token),
                    ("active", "=", True),
                    ("is_manual", "=", False),
                ],
                limit=1,
            )
        )
        if not channel:
            raise NotFound()
        return request.make_response(
            channel._export_ics(),
            headers=[
                ("Content-Type", "text/calendar; charset=utf-8"),
                ("Cache-Control", "no-store"),
                ("Content-Disposition", 'inline; filename="calendar.ics"'),
            ],
        )
