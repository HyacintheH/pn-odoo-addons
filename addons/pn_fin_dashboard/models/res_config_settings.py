from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pn_fin_concentration_threshold = fields.Float(
        string="Dependency alert threshold (%)",
        config_parameter="pn_fin_dashboard.concentration_threshold",
        default=30.0,
        help="A customer or a supplier above this share of the total is flagged.",
    )
    pn_fin_history_years = fields.Integer(
        string="Previous years shown",
        config_parameter="pn_fin_dashboard.history_years",
        default=2,
        help="Number of previous years shown next to the selected period "
        "(same dates, one year earlier each time).",
    )
