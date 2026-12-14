from datetime import datetime, time, timedelta

from odoo import api, fields, models

CHECK_IN_HOUR = 11
OWNER_STAY_HOURS = 2.0


class PnBooking(models.Model):
    _inherit = "pn.booking"

    housekeeping_attendance_id = fields.Many2one(
        "hr.attendance", string="Cleaning", copy=False, ondelete="set null"
    )

    @api.model_create_multi
    def create(self, vals_list):
        owners = self.env.ref(
            "pn_channel_ical.channel_owners", raise_if_not_found=False
        )
        for vals in vals_list:
            if (
                owners
                and "cleaning_hours" not in vals
                and vals.get("channel_id") == owners.id
            ):
                vals["cleaning_hours"] = OWNER_STAY_HOURS
        bookings = super().create(vals_list)
        bookings._housekeeping_sync()
        # The previous stay of the same guest may now be contiguous.
        self.search(
            [
                ("date_to", "in", bookings.mapped("date_from")),
                ("id", "not in", bookings.ids),
            ]
        )._housekeeping_sync()
        return bookings

    def write(self, vals):
        result = super().write(vals)
        if {"state", "date_from", "date_to", "cleaning_hours", "partner_id"} & set(
            vals
        ):
            self._housekeeping_sync()
            # The previous stay of the same guest may now be contiguous.
            self.search(
                [
                    ("date_to", "in", self.mapped("date_from")),
                    ("id", "not in", self.ids),
                ]
            )._housekeeping_sync()
        return result

    def unlink(self):
        self.housekeeping_attendance_id.unlink()
        return super().unlink()

    @api.model
    def _housekeeping_employee(self):
        params = self.env["ir.config_parameter"].sudo()
        value = params.get_param("pn_housekeeping.employee_id")
        employee = self.env["hr.employee"].sudo().browse(int(value or 0)).exists()
        return employee

    def _housekeeping_hours(self):
        """Hours of cleaning after the stay: none when the same guest stays on."""
        self.ensure_one()
        if self.state != "confirmed":
            return 0.0
        if self.partner_id and self.search_count(
            [
                ("partner_id", "=", self.partner_id.id),
                ("date_from", "=", self.date_to),
                ("state", "!=", "cancelled"),
            ]
        ):
            return 0.0
        return self.cleaning_hours

    def _housekeeping_sync(self):
        """Keep one attendance of the housekeeper per stay to clean up after."""
        employee = self._housekeeping_employee()
        for booking in self:
            hours = booking._housekeeping_hours() if employee else 0.0
            attendance = booking.housekeeping_attendance_id
            if hours <= 0:
                if attendance:
                    attendance.sudo().unlink()
                continue
            check_in = datetime.combine(booking.date_to, time(CHECK_IN_HOUR))
            vals = {
                "employee_id": employee.id,
                "check_in": check_in,
                "check_out": check_in + timedelta(hours=hours),
            }
            if attendance:
                attendance.sudo().write(vals)
            else:
                attendance = self.env["hr.attendance"].sudo().create(vals)
                booking.housekeeping_attendance_id = attendance
