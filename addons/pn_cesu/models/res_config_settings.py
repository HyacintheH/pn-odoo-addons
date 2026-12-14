from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pn_cesu_employee_id = fields.Many2one(
        "hr.employee",
        string="CESU employee",
        config_parameter="pn_cesu.employee_id",
        help="The housekeeper whose hours are recorded after each stay.",
    )
    pn_cesu_partner_id = fields.Many2one(
        "res.partner",
        string="Partner to bill",
        config_parameter="pn_cesu.partner_id",
        help="The partner of the monthly vendor bill, for example the CESU "
        "organisation.",
    )
    pn_cesu_hourly_rate = fields.Float(
        string="Hourly rate",
        config_parameter="pn_booking.cleaning_hourly_rate",
        default=15.0,
    )
