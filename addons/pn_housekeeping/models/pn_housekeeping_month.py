from datetime import datetime, time

from dateutil.relativedelta import relativedelta
from odoo import Command, api, fields, models
from odoo.exceptions import UserError


class PnHousekeepingMonth(models.Model):
    _name = "pn.housekeeping.month"
    _description = "Housekeeping month"
    _inherit = ["mail.thread"]
    _order = "month desc, id desc"

    employee_id = fields.Many2one("hr.employee", required=True, index=True)
    month = fields.Date(required=True, help="First day of the month.")
    currency_id = fields.Many2one(
        "res.currency", default=lambda self: self.env.company.currency_id
    )
    attendance_ids = fields.Many2many(
        "hr.attendance", compute="_compute_attendance_ids", string="Interventions"
    )
    total_hours = fields.Float(compute="_compute_totals")
    hourly_rate = fields.Float(
        default=lambda self: self.env["pn.booking"]._cleaning_rate()
    )
    amount = fields.Monetary(compute="_compute_totals")
    move_id = fields.Many2one("account.move", string="Vendor bill", copy=False)
    state = fields.Selection(
        [("draft", "To bill"), ("billed", "Billed")],
        compute="_compute_state",
        store=True,
    )

    _month_unique = models.Constraint(
        "UNIQUE(employee_id, month)", "This month already exists for this employee."
    )

    def _period(self):
        self.ensure_one()
        start = datetime.combine(self.month.replace(day=1), time.min)
        return start, start + relativedelta(months=1)

    @api.depends("employee_id", "month")
    def _compute_attendance_ids(self):
        for record in self:
            if not (record.employee_id and record.month):
                record.attendance_ids = False
                continue
            start, end = record._period()
            record.attendance_ids = self.env["hr.attendance"].search(
                [
                    ("employee_id", "=", record.employee_id.id),
                    ("check_in", ">=", start),
                    ("check_in", "<", end),
                    ("check_out", "!=", False),
                ],
                order="check_in",
            )

    @api.depends("attendance_ids.housekeeping_hours", "hourly_rate")
    def _compute_totals(self):
        for record in self:
            hours = sum(record.attendance_ids.mapped("housekeeping_hours"))
            record.total_hours = round(hours, 2)
            record.amount = record.total_hours * record.hourly_rate

    @api.depends("move_id")
    def _compute_state(self):
        for record in self:
            record.state = "billed" if record.move_id else "draft"

    @api.depends("employee_id.name", "month")
    def _compute_display_name(self):
        for record in self:
            record.display_name = (
                f"{record.month:%Y-%m} {record.employee_id.name or ''}".strip()
            )

    def _bill_partner(self):
        params = self.env["ir.config_parameter"].sudo()
        value = params.get_param("pn_housekeeping.partner_id")
        return self.env["res.partner"].browse(int(value or 0)).exists()

    def action_create_bill(self):
        """Draft vendor bill of the month: hours times the hourly rate."""
        product = self.env.ref("pn_base.product_cleaning_service").product_variant_id
        for record in self:
            if record.move_id:
                raise UserError(self.env._("This month is already billed."))
            if record.total_hours <= 0:
                raise UserError(self.env._("There are no hours to bill this month."))
            partner = self._bill_partner()
            if not partner:
                raise UserError(
                    self.env._(
                        "Select the partner to bill in the housekeeping settings."
                    )
                )
            end = record._period()[1]
            record.move_id = self.env["account.move"].create(
                {
                    "move_type": "in_invoice",
                    "partner_id": partner.id,
                    "invoice_date": (end - relativedelta(days=1)).date(),
                    "ref": f"Housekeeping {record.month:%Y-%m}",
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "product_id": product.id,
                                "name": self.env._(
                                    "Cleaning %(month)s", month=f"{record.month:%Y-%m}"
                                ),
                                "quantity": record.total_hours,
                                "price_unit": record.hourly_rate,
                            }
                        )
                    ],
                }
            )
        return True

    def action_open_bill(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": self.move_id.id,
            "view_mode": "form",
        }

    @api.model
    def _cron_create_previous_month(self):
        """On the 1st: prepare the month that just ended, if there are hours."""
        params = self.env["ir.config_parameter"].sudo()
        value = params.get_param("pn_housekeeping.employee_id")
        employee = self.env["hr.employee"].browse(int(value or 0)).exists()
        if not employee:
            return
        month = fields.Date.context_today(self).replace(day=1) - relativedelta(months=1)
        if self.search_count(
            [("employee_id", "=", employee.id), ("month", "=", month)]
        ):
            return
        record = self.create({"employee_id": employee.id, "month": month})
        if record.total_hours <= 0:
            record.unlink()
