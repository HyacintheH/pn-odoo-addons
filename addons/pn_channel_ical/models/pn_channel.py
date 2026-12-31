import logging
import secrets
from datetime import datetime

import requests
from odoo import api, fields, models
from odoo.exceptions import UserError

from .ical_parser import LOCAL_TZ, build_ics, parse_ics

_logger = logging.getLogger(__name__)

FETCH_TIMEOUT = 30
MAX_FEED_SIZE = 2 * 1024 * 1024
ALERT_AFTER_FAILURES = 3
# An imported feed that suddenly comes back empty is treated as an error when
# it used to hold at least this many upcoming stays.
EMPTY_FEED_GUARD = 3
# Airbnb closes the current night on its own and exports it like a stay.
AIRBNB_BLOCK_SUMMARY = "Airbnb (Not available)"


def _generate_token():
    return secrets.token_urlsafe(32)


class PnChannel(models.Model):
    _name = "pn.channel"
    _description = "Booking channel"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "sequence, id"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    is_manual = fields.Boolean(
        string="Manual",
        help="Stays are entered by hand (owner stays, works) and the channel "
        "is never synchronised.",
    )
    import_url = fields.Char(
        string="Import URL",
        groups="base.group_system",
        help="iCal feed published by the platform.",
    )
    export_token = fields.Char(
        string="Export token",
        copy=False,
        default=lambda self: _generate_token(),
        groups="base.group_system",
        readonly=True,
    )
    export_url = fields.Char(
        string="Export URL",
        compute="_compute_export_url",
        groups="base.group_system",
        help="Address to give to the platform so that it imports the other calendars.",
    )
    last_sync_date = fields.Datetime(string="Last synchronisation", readonly=True)
    last_sync_status = fields.Selection(
        [("never", "Never"), ("ok", "OK"), ("error", "Error")],
        string="Status",
        default="never",
        readonly=True,
    )
    last_sync_message = fields.Text(string="Message", readonly=True)
    failure_count = fields.Integer(string="Consecutive failures", readonly=True)
    event_ids = fields.One2many("pn.channel.event", "channel_id")

    _token_uniq = models.Constraint(
        "UNIQUE(export_token)", "The export token must be unique."
    )

    @api.depends("export_token")
    def _compute_export_url(self):
        base_url = self.env["ir.config_parameter"].sudo().get_param("web.base.url", "")
        for channel in self:
            if channel.export_token and not channel.is_manual:
                channel.export_url = f"{base_url}/pn/ical/{channel.export_token}.ics"
            else:
                channel.export_url = False

    def action_regenerate_token(self):
        for channel in self:
            channel.export_token = _generate_token()

    def action_sync(self):
        self._sync()
        self.env["pn.channel.event"]._detect_overlaps()

    # Synchronisation

    @api.model
    def _cron_sync(self):
        channels = self.search([("is_manual", "=", False), ("import_url", "!=", False)])
        channels._sync()
        self.env["pn.channel.event"]._detect_overlaps()

    def _sync(self):
        for channel in self.filtered(lambda c: not c.is_manual and c.import_url):
            try:
                with self.env.cr.savepoint():
                    content = channel._fetch_ics()
                    today = fields.Date.context_today(channel)
                    stays = parse_ics(content, today)
                    channel._apply_stays(stays, today)
            except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-except
                _logger.warning("iCal sync failed for channel %s: %s", channel.id, exc)
                channel._register_failure(exc)
            else:
                channel._register_success()

    def _fetch_ics(self):
        self.ensure_one()
        url = self.sudo().import_url
        if not url or not url.lower().startswith("https://"):
            raise UserError(self.env._("The import URL must start with https://"))
        response = requests.get(
            url,
            timeout=FETCH_TIMEOUT,
            stream=True,
            headers={"User-Agent": "pn-channel-ical"},
        )
        try:
            response.raise_for_status()
            content = response.raw.read(MAX_FEED_SIZE + 1, decode_content=True)
        finally:
            response.close()
        if len(content) > MAX_FEED_SIZE:
            raise UserError(self.env._("The feed is larger than 2 MB."))
        return content

    def _apply_stays(self, stays, today):
        self.ensure_one()
        events = self.env["pn.channel.event"].with_context(active_test=False)
        existing = {e.uid: e for e in events.search([("channel_id", "=", self.id)])}
        upcoming = [
            e for e in existing.values() if e.state == "active" and e.date_to >= today
        ]
        if not stays and len(upcoming) >= EMPTY_FEED_GUARD:
            raise UserError(
                self.env._(
                    "The feed is empty but %(count)s upcoming stays are known: "
                    "nothing was changed.",
                    count=len(upcoming),
                )
            )
        seen = set()
        for stay in stays:
            seen.add(stay["uid"])
            event = existing.get(stay["uid"])
            values = {
                "date_from": stay["date_from"],
                "date_to": stay["date_to"],
                "summary": stay["summary"],
                "state": "active",
            }
            if event:
                changed = {k: v for k, v in values.items() if event[k] != v}
                if changed:
                    event.write(changed)
            else:
                events.create(
                    {
                        **values,
                        "channel_id": self.id,
                        "uid": stay["uid"],
                        # Only set on creation: unticking it by hand sticks.
                        "is_ignored": self._is_same_day_block(stay),
                    }
                )
        for event in upcoming:
            if event.uid not in seen:
                event.state = "cancelled"

    @api.model
    def _is_same_day_block(self, stay):
        """A one-night Airbnb closure that first appears on the day itself."""
        # The cron user may be on UTC, still on the previous day after
        # midnight in France: use the date of the property.
        today = datetime.now(LOCAL_TZ).date()
        return (
            stay["summary"] == AIRBNB_BLOCK_SUMMARY
            and stay["date_from"] <= today
            and (stay["date_to"] - stay["date_from"]).days == 1
        )

    def _register_success(self):
        self.write(
            {
                "last_sync_date": fields.Datetime.now(),
                "last_sync_status": "ok",
                "last_sync_message": False,
                "failure_count": 0,
            }
        )

    def _register_failure(self, exc):
        self.ensure_one()
        failures = self.failure_count + 1
        message = str(exc)[:500]
        self.write(
            {
                "last_sync_date": fields.Datetime.now(),
                "last_sync_status": "error",
                "last_sync_message": message,
                "failure_count": failures,
            }
        )
        if failures == ALERT_AFTER_FAILURES:
            for user in self.env["pn.channel.event"]._notified_users():
                self.activity_schedule(
                    "mail.mail_activity_data_todo",
                    summary=self.env._("Calendar synchronisation keeps failing"),
                    note=message,
                    user_id=user.id,
                )

    # Export

    def _pn_ical_export_events(self):
        """Stays published to the platform of this channel.

        Returns ``(uid, date_from, date_to)`` tuples: the upcoming stays of all
        the other channels, never the ones of the channel itself. Other modules
        extend this method to add their own stays.
        """
        self.ensure_one()
        today = fields.Date.context_today(self)
        events = (
            self.env["pn.channel.event"]
            .sudo()
            .search(
                [
                    ("state", "=", "active"),
                    ("is_ignored", "=", False),
                    ("date_to", ">=", today),
                    ("channel_id", "!=", self.id),
                    ("channel_id.active", "=", True),
                ],
                order="date_from, id",
            )
        )
        return [
            (f"pn-{event.id}@pn-channel-ical", event.date_from, event.date_to)
            for event in events
        ]

    def _export_ics(self):
        self.ensure_one()
        return build_ics(self._pn_ical_export_events())
