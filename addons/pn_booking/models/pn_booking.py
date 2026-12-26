from datetime import timedelta

from markupsafe import Markup, escape
from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_amount

CLEANING_RATE_PARAM = "pn_booking.cleaning_hourly_rate"
DEFAULT_CLEANING_RATE = 15.0
# House + recording studio package: a price for the base number of nights, then a
# price per extra night (fewer nights lose that price per night). Cleaning of the
# studio adds hours for the housekeeper.
STUDIO_PARAMS = {
    "base_price": ("pn_booking.studio_base_price", 500.0),
    "base_nights": ("pn_booking.studio_base_nights", 3.0),
    "night_price": ("pn_booking.studio_night_price", 125.0),
    "cleaning_hours": ("pn_booking.studio_cleaning_hours", 2.0),
}
# E-mails to the guests, in days before the arrival: the preparation mail, and the
# keys the day before. A booking made inside the preparation delay gets one mail.
PREPARE_MAIL_DAYS = 7
KEYS_MAIL_DAYS = 1
THANKS_MAIL_WINDOW = 3


class PnBooking(models.Model):
    _name = "pn.booking"
    _description = "Booking"
    _inherit = ["mail.thread", "mail.activity.mixin", "pn.last.night.mixin"]
    _order = "date_from desc, id desc"

    name = fields.Char(default="New", copy=False, readonly=True)
    channel_id = fields.Many2one(
        "pn.channel",
        string="Source",
        required=True,
        index=True,
        default=lambda self: self.env.ref(
            "pn_booking.channel_direct", raise_if_not_found=False
        ),
    )
    is_direct = fields.Boolean(compute="_compute_is_direct")
    event_id = fields.Many2one(
        "pn.channel.event", string="Occupancy", copy=False, ondelete="set null"
    )
    partner_id = fields.Many2one("res.partner", string="Guest", tracking=True)
    date_from = fields.Date(string="Arrival", required=True, tracking=True)
    date_to = fields.Date(string="Departure", required=True, tracking=True)
    nights = fields.Integer(compute="_compute_nights", store=True)
    adults = fields.Integer(default=2)
    children = fields.Integer()
    state = fields.Selection(
        [
            ("to_complete", "To complete"),
            ("draft", "Draft"),
            ("option", "Quote sent"),
            ("confirmed", "Confirmed"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency", default=lambda self: self.env.company.currency_id
    )
    price_night = fields.Monetary(
        default=lambda self: self._default_price_night(),
        help="Price of one night. Change it for a negotiated price.",
    )
    amount_gross = fields.Monetary(
        string="Gross amount", help="Amount to declare, tourist tax excluded."
    )
    amount_net = fields.Monetary(
        string="Net amount", help="Amount received after the platform fees."
    )
    commission = fields.Monetary()
    transaction_fee = fields.Monetary()
    tourist_tax = fields.Monetary()
    payment_date = fields.Date()
    studio = fields.Boolean(
        string="Recording studio",
        help="House and recording studio package: the studio supplement is added "
        "to the nights, and the cleaning takes longer.",
    )
    cleaning_hours = fields.Float(default=6.0)
    cleaning_cost = fields.Monetary(compute="_compute_cleaning_cost", store=True)
    profit = fields.Monetary(compute="_compute_profit", store=True)
    sale_order_id = fields.Many2one("sale.order", string="Quote", copy=False)
    balance_paid = fields.Boolean(copy=False)
    confirmation_sent = fields.Boolean(copy=False)
    balance_reminder_sent = fields.Boolean(copy=False)
    arrival_mail_sent = fields.Boolean(copy=False)
    keys_mail_sent = fields.Boolean(copy=False)
    review_mail_sent = fields.Boolean(copy=False)

    _dates_check = models.Constraint(
        "CHECK(date_to > date_from)", "The departure must be after the arrival."
    )
    _guests_check = models.Constraint(
        "CHECK(adults >= 0 AND children >= 0)", "The guest numbers cannot be negative."
    )

    @api.model
    def _default_price_night(self):
        product = self.env.ref("pn_base.product_night", raise_if_not_found=False)
        return product.list_price if product else 0.0

    @api.model
    def _studio_param(self, key):
        name, default = STUDIO_PARAMS[key]
        value = self.env["ir.config_parameter"].sudo().get_param(name)
        try:
            return float(value) if value else default
        except ValueError:
            return default

    @api.model
    def _studio_price(self, nights):
        """Price of a stay of this many nights with the studio, nights included."""
        base_price = self._studio_param("base_price")
        base_nights = self._studio_param("base_nights")
        night_price = self._studio_param("night_price")
        price = base_price + (nights - base_nights) * night_price
        return max(round(price, 2), 0.0)

    def _studio_supplement(self):
        """What the studio adds to the nights of this booking."""
        self.ensure_one()
        if not self.studio:
            return 0.0
        price = self._studio_price(self.nights)
        return max(price - self.nights * self.price_night, 0.0)

    @api.onchange("studio")
    def _onchange_studio(self):
        hours = self._studio_param("cleaning_hours")
        for booking in self:
            booking.cleaning_hours += hours if booking.studio else -hours
            booking.cleaning_hours = max(booking.cleaning_hours, 0.0)

    @api.model
    def _cleaning_rate(self):
        value = self.env["ir.config_parameter"].sudo().get_param(CLEANING_RATE_PARAM)
        try:
            return float(value) if value else DEFAULT_CLEANING_RATE
        except ValueError:
            return DEFAULT_CLEANING_RATE

    @api.depends("channel_id")
    def _compute_is_direct(self):
        direct = self.env.ref("pn_booking.channel_direct", raise_if_not_found=False)
        for booking in self:
            booking.is_direct = bool(direct) and booking.channel_id == direct

    @api.depends("date_from", "date_to")
    def _compute_nights(self):
        for booking in self:
            if booking.date_from and booking.date_to:
                booking.nights = (booking.date_to - booking.date_from).days
            else:
                booking.nights = 0

    @api.depends("cleaning_hours")
    def _compute_cleaning_cost(self):
        rate = self._cleaning_rate()
        for booking in self:
            booking.cleaning_cost = booking.cleaning_hours * rate

    @api.depends("amount_net", "cleaning_cost")
    def _compute_profit(self):
        for booking in self:
            booking.profit = booking.amount_net - booking.cleaning_cost

    @api.depends("name", "channel_id.name", "partner_id.name", "nights")
    def _compute_display_name(self):
        for booking in self:
            if booking.nights > 1:
                duration = self.env._("%s nights", booking.nights)
            else:
                duration = self.env._("%s night", booking.nights)
            parts = [booking.name, booking.channel_id.name, booking.partner_id.name]
            parts.append(duration)
            booking.display_name = " - ".join(part for part in parts if part)

    def _is_blank(self):
        """True for an imported booking nobody has completed."""
        self.ensure_one()
        return (
            self.state == "to_complete"
            and not self.partner_id
            and not self.amount_gross
            and not self.amount_net
        )

    # ORM

    @api.model_create_multi
    def create(self, vals_list):
        hours = self._studio_param("cleaning_hours")
        usual = self.default_get(["cleaning_hours"])["cleaning_hours"]
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("pn.booking")
            if vals.get("studio") and "cleaning_hours" not in vals:
                vals["cleaning_hours"] = usual + hours
        bookings = super().create(vals_list)
        bookings._sync_event()
        return bookings

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get("pn_booking_no_sync") and (
            {"date_from", "date_to", "state"} & vals.keys()
        ):
            self._sync_event()
        return result

    def unlink(self):
        self.filtered("is_direct").event_id.with_context(pn_booking_no_sync=True).write(
            {"state": "cancelled"}
        )
        return super().unlink()

    # Occupancy

    def _sync_event(self):
        """Publish the dates of a quoted or confirmed direct booking."""
        for booking in self.filtered("is_direct"):
            event = booking.event_id.with_context(pn_booking_no_sync=True)
            if booking.state in ("option", "confirmed"):
                vals = {
                    "date_from": booking.date_from,
                    "date_to": booking.date_to,
                    "summary": booking.name,
                    "state": "active",
                }
                if event:
                    event.write(vals)
                else:
                    event = (
                        self.env["pn.channel.event"]
                        .with_context(pn_booking_no_sync=True)
                        .create({"channel_id": booking.channel_id.id, **vals})
                    )
                    booking.with_context(pn_booking_no_sync=True).event_id = event
            elif event:
                event.write({"state": "cancelled"})

    @api.model
    def _conflicting_events(self, date_from, date_to, exclude_event=None):
        """Active stays, whatever their source, that overlap these dates."""
        domain = [
            ("state", "=", "active"),
            ("is_ignored", "=", False),
            ("date_from", "<", date_to),
            ("date_to", ">", date_from),
        ]
        if exclude_event:
            domain.append(("id", "!=", exclude_event.id))
        return self.env["pn.channel.event"].sudo().search(domain)

    def _check_availability(self):
        """Refuse a stay that overlaps another one, whatever its source."""
        for booking in self:
            # Serialise the concurrent confirmations of the direct bookings.
            self.env.cr.execute(
                "SELECT id FROM pn_channel WHERE id = %s FOR UPDATE",
                [booking.channel_id.id],
            )
            conflicts = self._conflicting_events(
                booking.date_from, booking.date_to, exclude_event=booking.event_id
            )
            if conflicts:
                raise UserError(
                    self.env._(
                        "These dates are not available: %s.",
                        ", ".join(
                            f"{event.display_name} ({event.date_from} → "
                            f"{event.date_to})"
                            for event in conflicts
                        ),
                    )
                )

    # Quote

    def action_create_quote(self):
        self.ensure_one()
        if not self.partner_id:
            raise UserError(self.env._("Select the guest first."))
        if self.sale_order_id:
            raise UserError(self.env._("This booking already has a quote."))
        night = self.env.ref("pn_base.product_night").product_variant_id
        tax = self.env.ref("pn_base.product_tourist_tax").product_variant_id
        lines = [
            Command.create(
                {
                    "product_id": night.id,
                    "product_uom_qty": self.nights,
                    "price_unit": self.price_night,
                }
            ),
        ]
        supplement = self._studio_supplement()
        if supplement:
            studio = self.env.ref("pn_base.product_studio").product_variant_id
            lines.append(
                Command.create(
                    {
                        "product_id": studio.id,
                        "product_uom_qty": 1,
                        "price_unit": supplement,
                    }
                )
            )
        taxed_persons = self.adults * self.nights
        if taxed_persons:
            lines.append(
                Command.create({"product_id": tax.id, "product_uom_qty": taxed_persons})
            )
        # Texts in the language of the guest, not of whoever makes the quote.
        lang = self.partner_id.lang or "fr_FR"
        note = Markup("<p>%s</p>") % self.with_context(lang=lang).env._(
            "Cleaning included, bed linen and towels provided."
        )
        terms = self.env.company.with_context(lang=lang).invoice_terms
        if terms:
            # The legal mention of the company (VAT) stays on the quote.
            note += terms
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner_id.id,
                "origin": self.name,
                "note": note,
                "pn_deposit": True,
                "pn_date_from": self.date_from,
                "pn_date_to": self.date_to,
                "pn_adults": self.adults,
                "pn_children": self.children,
                "order_line": lines,
            }
        )
        self.write(
            {
                "sale_order_id": order.id,
                "amount_gross": self.nights * self.price_night + supplement,
                "tourist_tax": taxed_persons * tax.lst_price,
            }
        )
        return self._open_quote()

    def _open_quote(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "res_id": self.sale_order_id.id,
            "view_mode": "form",
        }

    def action_open_quote(self):
        return self._open_quote()

    # Workflow

    def action_set_option(self):
        """Hold the dates and send the quote."""
        self.ensure_one()
        self._check_availability()
        self.state = "option"
        order = self.sale_order_id
        if order and order.state in ("draft", "sent"):
            return order.action_quotation_send()
        return True

    def action_confirm(self):
        """Confirm the booking, once the deposit is paid or the stay is completed."""
        todo = self.filtered(lambda booking: booking.state != "confirmed")
        todo.filtered("is_direct")._check_availability()
        todo.write({"state": "confirmed"})
        for booking in todo.filtered("is_direct"):
            booking._send_booked_mail()
            booking.confirmation_sent = True
        orders = todo.sale_order_id.filtered(lambda o: o.state in ("draft", "sent"))
        if orders:
            orders.action_confirm()
        return True

    def action_cancel(self):
        self.write({"state": "cancelled"})
        return True

    def action_draft(self):
        self.write({"state": "draft"})
        return True

    def action_balance_paid(self):
        self.write({"balance_paid": True})
        return True

    # E-mails

    def _notification_texts(self, kind):
        """Subject and lines of the internal e-mail about a website booking."""
        self.ensure_one()
        if kind == "confirmed":
            subject = self.env._("Booking confirmed: %s", self.name)
        else:
            subject = self.env._("New booking request: %s", self.name)
        lines = [
            self.env._("Guest: %s", self.partner_id.name),
            self.env._(
                "Stay: %(start)s to %(end)s (%(nights)s nights)",
                start=self.date_from,
                end=self.date_to,
                nights=self.nights,
            ),
            self.env._(
                "Guests: %(adults)s adults, %(children)s children",
                adults=self.adults,
                children=self.children,
            ),
        ]
        if self.studio:
            lines.append(self.env._("With the recording studio"))
        order = self.sale_order_id
        if order:
            total = format_amount(self.env, order.amount_total, order.currency_id)
            lines.append(self.env._("Total: %s", total))
        return subject, lines

    def _notify_staff(self, kind):
        """E-mail the notification group about a website booking."""
        self.ensure_one()
        url = f"{self.get_base_url()}/odoo/pn.booking/{self.id}"
        link = f'<p><a href="{url}">{escape(self.name)}</a></p>'
        for user in self.env["pn.channel.event"]._notified_users():
            if not user.email:
                continue
            booking = self.with_context(lang=user.lang)
            subject, lines = booking._notification_texts(kind)
            body = "".join(f"<p>{escape(line)}</p>" for line in lines)
            self.env["mail.mail"].sudo().create(
                {
                    "subject": subject,
                    "body_html": body + link,
                    "email_from": self.env.company.email_formatted
                    or user.email_formatted,
                    "email_to": user.email,
                    "auto_delete": True,
                }
            )

    def pn_mail_values(self):
        """What the e-mails to the guest say about the house, from the company."""
        self.ensure_one()
        company = self.env.company
        cohost = company.pn_cohost_id
        town = " ".join(part for part in (company.zip, company.city) if part)
        today = fields.Date.context_today(self)
        partner = self.partner_id
        return {
            "first_name": partner.pn_first_name or partner.name or "",
            "review_url": company.pn_review_url or "",
            "address": ", ".join(part for part in (company.street, town) if part),
            "cohost_name": (cohost.name or "").split()[0] if cohost.name else "",
            "cohost_phone": cohost.phone or "",
            "key_code": company.pn_key_box_code or "",
            "signature": company.pn_mail_signature or company.name,
            "arrives_tomorrow": self.date_from == today + timedelta(days=1),
        }

    def _send_booked_mail(self):
        """First e-mail; one single mail when the arrival is close."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        if self.date_from < today:
            return False
        if (self.date_from - today).days <= PREPARE_MAIL_DAYS:
            sent = self._send_template("pn_booking.mail_template_booked_late")
            if sent:
                self.arrival_mail_sent = True
            return sent
        return self._send_template("pn_booking.mail_template_booked")

    def _send_template(self, xmlid):
        self.ensure_one()
        if not self.partner_id.email:
            return False
        # The French template has no suffix; other foreigners read English.
        lang = (self.partner_id.lang or "fr")[:2]
        if lang != "fr":
            xmlid += f"_{lang if lang in ('de', 'nl', 'it', 'es', 'zh') else 'en'}"
        self.env.ref(xmlid).send_mail(self.id)
        return True

    @api.model
    def _cron_send_guest_mails(self):
        """Preparation mail a week before, keys the day before, thanks after."""
        today = fields.Date.context_today(self)
        direct = self.env.ref("pn_booking.channel_direct")
        base = [("channel_id", "=", direct.id), ("state", "=", "confirmed")]
        prepare = self.search(
            base
            + [
                ("arrival_mail_sent", "=", False),
                ("date_from", ">=", today),
                ("date_from", "<=", today + timedelta(days=PREPARE_MAIL_DAYS)),
            ]
        )
        for booking in prepare:
            if booking._send_template("pn_booking.mail_template_prepare"):
                booking.arrival_mail_sent = True
        keys = self.search(
            base
            + [
                ("keys_mail_sent", "=", False),
                ("date_from", ">=", today),
                ("date_from", "<=", today + timedelta(days=KEYS_MAIL_DAYS)),
            ]
        )
        for booking in keys.filtered(lambda b: b.env.company.pn_key_box_code):
            if booking._send_template("pn_booking.mail_template_keys"):
                booking.keys_mail_sent = True
        thanks = self.search(
            base
            + [
                ("review_mail_sent", "=", False),
                ("date_to", "<=", today),
                ("date_to", ">=", today - timedelta(days=THANKS_MAIL_WINDOW)),
            ]
        )
        for booking in thanks:
            if booking._send_template("pn_booking.mail_template_thanks"):
                booking.review_mail_sent = True
