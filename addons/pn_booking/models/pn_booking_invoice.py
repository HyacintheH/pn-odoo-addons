from odoo import Command, api, fields, models

FORECAST_STATES = ("to_complete", "option", "confirmed")
FORECAST_TRIGGERS = {
    "state",
    "date_from",
    "date_to",
    "channel_id",
    "partner_id",
    "price_night",
    "amount_gross",
    "tourist_tax",
    "adults",
}


class PnBooking(models.Model):
    _inherit = "pn.booking"

    platform_ref = fields.Char(
        string="Platform reference",
        copy=False,
        index=True,
        help="Reservation number given by the platform.",
    )
    invoice_id = fields.Many2one(
        "account.move",
        copy=False,
        ondelete="set null",
        domain="[('move_type', '=', 'out_invoice')]",
    )
    commission_bill_id = fields.Many2one(
        "account.move",
        string="Commission bill",
        copy=False,
        ondelete="set null",
        domain="[('move_type', '=', 'in_invoice')]",
        help="Monthly bill of the platform that includes the commission.",
    )
    invoice_is_forecast = fields.Boolean(related="invoice_id.pn_forecast")

    # ORM

    @api.model_create_multi
    def create(self, vals_list):
        bookings = super().create(vals_list)
        bookings._forecast_sync()
        return bookings

    def write(self, vals):
        result = super().write(vals)
        if FORECAST_TRIGGERS & vals.keys():
            self._forecast_sync()
        return result

    def unlink(self):
        self.filtered("invoice_is_forecast").invoice_id.sudo().unlink()
        return super().unlink()

    # Smart buttons

    def _open_move(self, move):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": move.id,
            "view_mode": "form",
        }

    def action_open_invoice(self):
        return self._open_move(self.invoice_id)

    def action_open_commission_bill(self):
        return self._open_move(self.commission_bill_id)

    # Forecast invoice

    def _forecast_has_journal(self):
        return bool(
            self.env["account.journal"]
            .sudo()
            .search([("type", "=", "sale"), ("company_id", "=", self.env.company.id)])
        )

    def _forecast_partner(self):
        self.ensure_one()
        channel_partner = self.channel_id.partner_id
        if self.is_direct:
            return self.partner_id or channel_partner
        return channel_partner or self.partner_id

    def _forecast_wanted(self):
        """True when a stay brings revenue that no real invoice covers yet."""
        self.ensure_one()
        owners = self.env.ref(
            "pn_channel_ical.channel_owners", raise_if_not_found=False
        )
        if self.state not in FORECAST_STATES or self.channel_id == owners:
            return False
        order = self.sale_order_id
        if order and order.invoice_ids.filtered(lambda move: move.state != "cancel"):
            return False
        return bool(self._forecast_partner())

    def _forecast_lines(self):
        self.ensure_one()
        night = self.env.ref("pn_base.product_night").product_variant_id
        lang = self._forecast_partner().lang or "fr_FR"
        translate = self.with_context(lang=lang).env._
        if self.amount_gross:
            amount = self.amount_gross
            label = translate(
                "Nights %(start)s to %(end)s (%(count)s)",
                start=self.date_from,
                end=self.date_to,
                count=self.nights,
            )
        else:
            price = self.channel_id._average_night_price() or self.price_night
            amount = round(price * self.nights, 2)
            label = translate(
                "Nights %(start)s to %(end)s (%(count)s), estimate",
                start=self.date_from,
                end=self.date_to,
                count=self.nights,
            )
        lines = [
            Command.create(
                {
                    "product_id": night.id,
                    "name": label,
                    "quantity": 1,
                    "price_unit": amount,
                    "tax_ids": [Command.clear()],
                }
            )
        ]
        tax = self.env.ref("pn_base.product_tourist_tax").product_variant_id
        tax_amount = 0.0
        if not self.channel_id.tourist_tax_by_platform:
            if self.tourist_tax:
                tax_amount = self.tourist_tax
            elif self.channel_id.is_manual:
                tax_amount = self.adults * self.nights * tax.lst_price
        if tax_amount:
            lines.append(
                Command.create(
                    {
                        "product_id": tax.id,
                        "quantity": 1,
                        "price_unit": tax_amount,
                        "tax_ids": [Command.clear()],
                    }
                )
            )
        return lines

    def _forecast_sync(self):
        """Create, update or delete the forecast invoice of each booking."""
        if not self._forecast_has_journal():
            return
        moves = self.env["account.move"].sudo()
        for booking in self:
            invoice = booking.invoice_id.sudo()
            if invoice and not invoice.pn_forecast:
                continue  # a real invoice: never touched
            if not booking._forecast_wanted():
                if invoice:
                    booking.invoice_id = False
                    invoice.unlink()
                continue
            vals = {
                "partner_id": booking._forecast_partner().id,
                "invoice_date": booking.date_to,
                "ref": self.env._("Forecast %s", booking.name),
                "invoice_line_ids": [Command.clear()] + booking._forecast_lines(),
            }
            if invoice:
                invoice.write(vals)
            else:
                invoice = moves.create(
                    {**vals, "move_type": "out_invoice", "pn_forecast": True}
                )
                booking.invoice_id = invoice

    @api.model
    def forecast_refresh(self):
        """Bring every forecast invoice up to date (daily, or on demand)."""
        bookings = self.sudo().search(
            [
                "|",
                ("state", "in", FORECAST_STATES),
                ("invoice_id.pn_forecast", "=", True),
            ]
        )
        bookings._forecast_sync()
        return len(bookings)
