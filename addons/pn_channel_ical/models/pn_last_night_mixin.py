from datetime import timedelta

from odoo import api, fields, models


class PnLastNightMixin(models.AbstractModel):
    """End of the bar in the calendars.

    Odoo colours the end date of a calendar event. The departure day is free for
    the next guests: the calendars stop at the last occupied night.
    """

    _name = "pn.last.night.mixin"
    _description = "Last night of a stay"

    date_to = fields.Date(string="Departure")
    last_night = fields.Date(
        compute="_compute_last_night", inverse="_inverse_last_night", store=True
    )

    @api.depends("date_to")
    def _compute_last_night(self):
        for stay in self:
            stay.last_night = stay.date_to and stay.date_to - timedelta(days=1)

    def _inverse_last_night(self):
        for stay in self:
            if stay.last_night:
                stay.date_to = stay.last_night + timedelta(days=1)

    @api.model
    def default_get(self, fields_list):
        """Dates drawn on the calendar: they end with the last night."""
        values = super().default_get(fields_list)
        last_night = fields.Date.to_date(self.env.context.get("default_last_night"))
        if last_night and "date_to" in fields_list:
            values["date_to"] = last_night + timedelta(days=1)
        return values

    @api.model_create_multi
    def create(self, vals_list):
        # The departure typed in the form wins over the dates drawn first.
        for vals in vals_list:
            date_to = fields.Date.to_date(vals.get("date_to"))
            if date_to:
                vals["last_night"] = date_to - timedelta(days=1)
        return super().create(vals_list)
