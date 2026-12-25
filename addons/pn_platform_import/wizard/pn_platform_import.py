import base64

from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from . import airbnb_csv

AMOUNT_FIELDS = ("amount_gross", "commission", "transaction_fee", "amount_net")
VALUE_FIELDS = AMOUNT_FIELDS + (
    "platform_ref",
    "adults",
    "children",
    "tourist_tax",
    "payment_date",
)
# Account codes of the French chart, the journal default is used without them.
COMMISSION_ACCOUNT = "6222"
FEE_ACCOUNT = "6278"


class PnPlatformImport(models.TransientModel):
    _name = "pn.platform.import"
    _description = "Import of a platform export"

    platform = fields.Selection(
        [("airbnb", "Airbnb")], default="airbnb", required=True
    )
    data_file = fields.Binary(string="Export file", attachment=False)
    state = fields.Selection(
        [("upload", "Upload"), ("preview", "Preview"), ("done", "Done")],
        default="upload",
    )
    line_ids = fields.One2many("pn.platform.import.line", "import_id")
    unknown_rows = fields.Text(string="Rows not recognised", readonly=True)
    result = fields.Text(readonly=True)

    def _channel(self):
        return self.env.ref(f"pn_channel_ical.channel_{self.platform}")

    def _reopen(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_preview(self):
        """Read the file and show what would change. Nothing is written."""
        self.ensure_one()
        if not self.data_file:
            raise UserError(self.env._("Choose the export file first."))
        try:
            stays, unknown = airbnb_csv.parse(base64.b64decode(self.data_file))
        except ValueError as error:
            raise UserError(
                self.env._(
                    "This file is not the expected Airbnb export (CSV with French "
                    "headers). Missing or unreadable: %s",
                    error,
                )
            ) from error
        self.write(
            {
                # The file holds guest names and phone numbers: not kept.
                "data_file": False,
                "state": "preview",
                "unknown_rows": "\n".join(unknown),
                "line_ids": [Command.clear()]
                + [Command.create(self._line_values(stay)) for stay in stays],
            }
        )
        return self._reopen()

    def _find_booking(self, stay):
        Booking = self.env["pn.booking"]
        domain = [("channel_id", "=", self._channel().id)]
        booking = Booking.search(
            domain + [("platform_ref", "=", stay["platform_ref"])], limit=1
        )
        return booking or Booking.search(
            domain
            + [
                ("platform_ref", "=", False),
                ("state", "!=", "cancelled"),
                ("date_from", "=", stay["date_from"]),
                ("date_to", "=", stay["date_to"]),
            ],
            limit=1,
        )

    def _line_values(self, stay):
        booking = self._find_booking(stay)
        status = self._status(booking, stay)
        return {
            **stay,
            "booking_id": booking.id,
            "status": status,
            "apply": status == "to_complete",
        }

    def _status(self, booking, stay):
        if not booking:
            return "missing"
        known = [name for name in AMOUNT_FIELDS if booking[name]]
        same_dates = (booking.date_from, booking.date_to) == (
            stay["date_from"],
            stay["date_to"],
        )
        differs = any(
            booking.currency_id.compare_amounts(booking[name], stay[name])
            for name in known
        )
        if booking.state == "cancelled" or not same_dates or differs:
            return "difference"
        complete = booking.platform_ref and booking.amount_gross and booking.amount_net
        return "imported" if complete else "to_complete"

    def action_apply(self):
        """Write the ticked lines, then prepare the commission bills."""
        self.ensure_one()
        lines = self.line_ids.filtered("apply")
        if not lines:
            raise UserError(self.env._("Tick at least one stay."))
        bookings = self.env["pn.booking"]
        for line in lines:
            bookings |= line._apply()
        messages = [self.env._("Stays updated: %s", len(bookings))]
        messages += self._commission_bills(bookings)
        self.write({"state": "done", "result": "\n".join(messages)})
        return self._reopen()

    def _commission_bills(self, bookings):
        """One draft bill per month of departure for the fees not billed yet."""
        months = {}
        for booking in bookings.filtered(
            lambda b: not b.commission_bill_id
            and b.commission + b.transaction_fee > 0
        ).sorted("date_to"):
            month = booking.date_to.strftime("%Y-%m")
            months.setdefault(month, self.env["pn.booking"])
            months[month] |= booking
        if not months:
            return []
        channel = self._channel()
        if not channel.partner_id:
            return [
                self.env._(
                    "No commission bill: set the accounting partner of %s.",
                    channel.name,
                )
            ]
        return [
            self._commission_bill(channel, month, stays)
            for month, stays in months.items()
        ]

    def _commission_bill(self, channel, month, bookings):
        Move = self.env["account.move"]
        last_day = max(bookings.mapped("date_to"))
        first_day = last_day.replace(day=1)
        domain = [
            ("move_type", "=", "in_invoice"),
            ("partner_id", "=", channel.partner_id.id),
            ("state", "!=", "cancel"),
            ("invoice_date", ">=", first_day),
            ("invoice_date", "<=", fields.Date.end_of(first_day, "month")),
        ]
        if Move.search_count(domain + [("pn_import_commission", "=", False)]):
            return self.env._(
                "%(month)s: a bill of the platform already exists, no commission "
                "bill prepared. Check it covers these stays.",
                month=month,
            )
        lines = []
        for booking in bookings:
            for field_name, code, label in (
                ("commission", COMMISSION_ACCOUNT, self.env._("Service fee")),
                ("transaction_fee", FEE_ACCOUNT, self.env._("Payment fee")),
            ):
                if booking[field_name]:
                    lines.append(
                        Command.create(
                            self._bill_line(booking, label, booking[field_name], code)
                        )
                    )
        bill = Move.search(
            domain
            + [("pn_import_commission", "=", True), ("state", "=", "draft")],
            limit=1,
        )
        if bill:
            bill.write({"invoice_line_ids": lines})
        else:
            bill = Move.create(
                {
                    "move_type": "in_invoice",
                    "partner_id": channel.partner_id.id,
                    "invoice_date": last_day,
                    "ref": f"Commission {channel.name} {month} ({bookings[0].name})",
                    "pn_import_commission": True,
                    "invoice_line_ids": lines,
                }
            )
        bookings.write({"commission_bill_id": bill.id})
        return self.env._("%s: draft commission bill prepared.", month)

    def _bill_line(self, booking, label, amount, code):
        values = {
            "name": f"{label} {booking.platform_ref} ({booking.date_from} - "
            f"{booking.date_to})",
            "quantity": 1,
            "price_unit": amount,
            "tax_ids": [Command.clear()],
        }
        account = self.env["account.account"].search(
            [("code", "=like", f"{code}%")], limit=1
        )
        if account:
            values["account_id"] = account.id
        return values


class PnPlatformImportLine(models.TransientModel):
    _name = "pn.platform.import.line"
    _description = "Stay of a platform export"
    _order = "date_from, id"

    import_id = fields.Many2one("pn.platform.import", ondelete="cascade")
    apply = fields.Boolean(string="Import")
    status = fields.Selection(
        [
            ("to_complete", "To complete"),
            ("imported", "Already imported"),
            ("difference", "Difference"),
            ("missing", "No booking"),
        ],
        readonly=True,
    )
    booking_id = fields.Many2one("pn.booking", readonly=True)
    currency_id = fields.Many2one(
        "res.currency", default=lambda self: self.env.company.currency_id
    )
    platform_ref = fields.Char(string="Platform reference", readonly=True)
    date_from = fields.Date(string="Arrival", readonly=True)
    date_to = fields.Date(string="Departure", readonly=True)
    payment_date = fields.Date(readonly=True)
    adults = fields.Integer(readonly=True)
    children = fields.Integer(readonly=True)
    amount_gross = fields.Monetary(string="Gross amount", readonly=True)
    commission = fields.Monetary(readonly=True)
    transaction_fee = fields.Monetary(readonly=True)
    tourist_tax = fields.Monetary(readonly=True)
    amount_net = fields.Monetary(string="Net amount", readonly=True)
    booking_gross = fields.Monetary(
        string="Gross in Odoo", compute="_compute_booking_gross"
    )

    @api.depends("booking_id")
    def _compute_booking_gross(self):
        for line in self:
            line.booking_gross = line.booking_id.amount_gross

    def _apply(self):
        """Write the line on its booking, created when there is none."""
        self.ensure_one()
        values = {name: self[name] for name in VALUE_FIELDS}
        dates = {"date_from": self.date_from, "date_to": self.date_to}
        # Looked up again: the same file may have been applied meanwhile.
        booking = self.booking_id or self.import_id._find_booking(
            {"platform_ref": self.platform_ref, **dates}
        )
        if booking:
            if booking.state in ("to_complete", "draft"):
                values["state"] = "confirmed"
            booking.write({**dates, **values})
            return booking
        channel = self.import_id._channel()
        event = self.env["pn.channel.event"].search(
            [
                ("channel_id", "=", channel.id),
                ("date_from", "=", self.date_from),
                ("date_to", "=", self.date_to),
                ("state", "=", "active"),
                ("booking_ids", "=", False),
            ],
            limit=1,
        )
        return self.env["pn.booking"].create(
            {
                **dates,
                **values,
                "channel_id": channel.id,
                "event_id": event.id,
                "state": "confirmed",
            }
        )
