from odoo import Command, fields, models


class AccountMove(models.Model):
    _name = "account.move"
    _inherit = ["account.move", "pn.stay.mixin"]

    pn_forecast = fields.Boolean(
        string="Forecast",
        copy=False,
        help="Draft invoice standing for a stay not yet paid, kept up to date "
        "from the booking. It is cleared when the invoice is posted.",
    )

    def _post(self, soft=True):
        self.filtered("pn_forecast").write({"pn_forecast": False})
        return super()._post(soft=soft)

    def _pn_stay_editable(self):
        return self.state == "draft" and self.move_type in ("out_invoice", "out_refund")

    def _pn_stay_lines(self):
        return self.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
        )

    def _pn_line_qty_field(self):
        return "quantity"

    def _pn_stay_command_field(self):
        return "invoice_line_ids"

    def _pn_stay_line_commands(self, product, qty):
        return [Command.create({"product_id": product.id, "quantity": qty})]
