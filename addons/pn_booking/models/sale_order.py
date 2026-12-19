from odoo import Command, api, fields, models

from .pn_stay_mixin import DEPOSIT_PERCENT


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["sale.order", "pn.stay.mixin"]

    pn_booking_ids = fields.One2many("pn.booking", "sale_order_id")
    pn_deposit = fields.Boolean(
        string="30% deposit",
        copy=False,
        help="Ask a 30% deposit to confirm the stay. The quote then shows the "
        "bank details and the guest can also pay the deposit by card.",
    )

    @api.depends("company_id", "pn_deposit")
    def _compute_require_payment(self):
        result = super()._compute_require_payment()
        self.filtered("pn_deposit").require_payment = True
        return result

    @api.depends("require_payment", "pn_deposit")
    def _compute_prepayment_percent(self):
        result = super()._compute_prepayment_percent()
        self.filtered("pn_deposit").prepayment_percent = DEPOSIT_PERCENT
        return result

    @api.onchange("pn_deposit")
    def _onchange_pn_deposit(self):
        for order in self:
            order.require_payment = order.pn_deposit
            if order.pn_deposit:
                order.prepayment_percent = DEPOSIT_PERCENT

    @api.model
    def _pn_deposit_vals(self, vals):
        if "pn_deposit" not in vals:
            return vals
        vals = dict(vals)
        vals.setdefault("require_payment", bool(vals["pn_deposit"]))
        if vals["pn_deposit"]:
            vals.setdefault("prepayment_percent", DEPOSIT_PERCENT)
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._pn_deposit_vals(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._pn_deposit_vals(vals))

    def _pn_stay_editable(self):
        return self.state in ("draft", "sent")

    def _pn_stay_lines(self):
        return self.order_line.filtered(lambda line: not line.display_type)

    def _pn_line_qty_field(self):
        return "product_uom_qty"

    def _pn_stay_command_field(self):
        return "order_line"

    def _pn_stay_line_commands(self, product, qty):
        return [Command.create({"product_id": product.id, "product_uom_qty": qty})]

    def _prepare_invoice(self):
        vals = super()._prepare_invoice()
        vals.update(
            {
                "pn_date_from": self.pn_date_from,
                "pn_date_to": self.pn_date_to,
                "pn_adults": self.pn_adults,
                "pn_children": self.pn_children,
                "pn_guest_notes": self.pn_guest_notes,
            }
        )
        return vals

    def action_confirm(self):
        result = super().action_confirm()
        # A deposit paid on the portal confirms the order: confirm the booking.
        bookings = self.pn_booking_ids.filtered(
            lambda booking: booking.state in ("draft", "option")
        )
        if bookings:
            bookings.action_confirm()
        return result
