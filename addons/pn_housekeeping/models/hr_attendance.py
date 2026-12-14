from odoo import api, fields, models


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    housekeeping_hours = fields.Float(
        string="Hours",
        compute="_compute_housekeeping_hours",
        help="Time between the check-in and the check-out, no break deducted.",
    )

    @api.depends("check_in", "check_out")
    def _compute_housekeeping_hours(self):
        for attendance in self:
            if attendance.check_in and attendance.check_out:
                delta = attendance.check_out - attendance.check_in
                attendance.housekeeping_hours = delta.total_seconds() / 3600
            else:
                attendance.housekeeping_hours = 0.0
