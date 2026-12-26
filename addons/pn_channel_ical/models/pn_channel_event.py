import uuid

from markupsafe import escape
from odoo import api, fields, models


class PnChannelEvent(models.Model):
    _name = "pn.channel.event"
    _inherit = ["pn.last.night.mixin"]
    _description = "Stay or block on a channel"
    _order = "date_from desc, id desc"

    channel_id = fields.Many2one(
        "pn.channel", required=True, index=True, ondelete="cascade"
    )
    channel_is_manual = fields.Boolean(related="channel_id.is_manual")
    uid = fields.Char(
        string="UID",
        required=True,
        copy=False,
        default=lambda self: uuid.uuid4().hex,
    )
    date_from = fields.Date(string="Arrival", required=True)
    date_to = fields.Date(
        string="Departure",
        required=True,
        help="Departure day: the night of this day is not occupied.",
    )
    summary = fields.Char(help="Text sent by the platform. It is never exported.")
    state = fields.Selection(
        [("active", "Active"), ("cancelled", "Cancelled")],
        string="Status",
        default="active",
        required=True,
    )
    is_ignored = fields.Boolean(
        string="Ignored",
        help="Keep the event visible, but neither publish it to the other "
        "platforms nor report overlaps with it. Use it for platform closures "
        "that are not real stays. A new synchronisation never resets it.",
    )
    nights = fields.Integer(compute="_compute_nights")
    has_overlap = fields.Boolean(compute="_compute_has_overlap")
    overlap_ack_ids = fields.Many2many(
        "pn.channel.event",
        "pn_channel_event_overlap_rel",
        "event_id",
        "other_id",
        string="Overlaps already reported",
        copy=False,
    )

    _uid_uniq = models.Constraint(
        "UNIQUE(channel_id, uid)", "This event already exists on the channel."
    )
    _dates_check = models.Constraint(
        "CHECK(date_to > date_from)", "The departure must be after the arrival."
    )

    @api.depends("date_from", "date_to")
    def _compute_nights(self):
        for event in self:
            if event.date_from and event.date_to:
                event.nights = (event.date_to - event.date_from).days
            else:
                event.nights = 0

    @api.depends("channel_id.name", "channel_is_manual", "summary", "nights")
    def _compute_display_name(self):
        for event in self:
            if event.nights > 1:
                duration = self.env._("%s nights", event.nights)
            else:
                duration = self.env._("%s night", event.nights)
            parts = [event.channel_id.name or ""]
            if event.channel_is_manual and event.summary:
                parts.append(event.summary)
            parts.append(duration)
            event.display_name = " - ".join(parts)

    def _compute_has_overlap(self):
        for event in self:
            event.has_overlap = bool(
                event.state == "active"
                and not event.is_ignored
                and event._overlapping()
            )

    def _overlapping(self):
        """Active events of other channels that overlap this one."""
        self.ensure_one()
        return self.search(
            [
                ("state", "=", "active"),
                ("is_ignored", "=", False),
                ("channel_id", "!=", self.channel_id.id),
                ("date_from", "<", self.date_to),
                ("date_to", ">", self.date_from),
            ]
        )

    def write(self, vals):
        result = super().write(vals)
        if "date_from" in vals or "date_to" in vals:
            # The overlaps of a moved event are new overlaps.
            self.overlap_ack_ids = [(5, 0, 0)]
            others = self.search([("overlap_ack_ids", "in", self.ids)])
            others.write({"overlap_ack_ids": [(3, event_id) for event_id in self.ids]})
        return result

    # Overlap detection

    @api.model
    def _notified_users(self):
        """Members of the notification group, the administrator when it is empty."""
        group = self.env.ref("pn_channel_ical.group_notified")
        users = group.sudo().user_ids.filtered("active")
        if users:
            return users
        return (
            self.env.ref("base.user_admin", raise_if_not_found=False) or self.env.user
        )

    @api.model
    def _detect_overlaps(self):
        """Warn once about each pair of upcoming stays that overlap."""
        today = fields.Date.context_today(self)
        events = self.sudo().search(
            [
                ("state", "=", "active"),
                ("is_ignored", "=", False),
                ("date_to", ">", today),
            ],
            order="date_from, id",
        )
        for index, first in enumerate(events):
            for second in events[index + 1 :]:
                if second.date_from >= first.date_to:
                    break
                if first.channel_id == second.channel_id:
                    continue
                if second in first.overlap_ack_ids or first in second.overlap_ack_ids:
                    continue
                first._notify_overlap(second)
                first.overlap_ack_ids = [(4, second.id)]

    def _notify_overlap(self, other):
        self.ensure_one()
        subject = self.env._("Double booking detected")
        text = self.env._(
            "%(first)s (%(first_from)s to %(first_to)s) overlaps %(second)s "
            "(%(second_from)s to %(second_to)s).",
            first=self.channel_id.name,
            first_from=self.date_from,
            first_to=self.date_to,
            second=other.channel_id.name,
            second_from=other.date_from,
            second_to=other.date_to,
        )
        for user in self._notified_users():
            self.channel_id.activity_schedule(
                "mail.mail_activity_data_todo",
                summary=subject,
                note=text,
                user_id=user.id,
            )
            if user.email:
                self.env["mail.mail"].sudo().create(
                    {
                        "subject": subject,
                        "body_html": f"<p>{escape(text)}</p>",
                        "email_from": self.env.company.email_formatted
                        or user.email_formatted,
                        "email_to": user.email,
                        "auto_delete": True,
                    }
                )
