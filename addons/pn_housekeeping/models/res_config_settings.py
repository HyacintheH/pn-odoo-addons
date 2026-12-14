from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pn_housekeeping_employee_id = fields.Many2one(
        "hr.employee",
        string="Housekeeper",
        config_parameter="pn_housekeeping.employee_id",
        help="The housekeeper whose hours are recorded after each stay.",
    )
    pn_housekeeping_partner_id = fields.Many2one(
        "res.partner",
        string="Partner to bill",
        config_parameter="pn_housekeeping.partner_id",
        help="The partner of the monthly vendor bill, for example the "
        "home-employment organisation.",
    )
    pn_housekeeping_hourly_rate = fields.Float(
        string="Hourly rate",
        config_parameter="pn_booking.cleaning_hourly_rate",
        default=15.0,
    )
