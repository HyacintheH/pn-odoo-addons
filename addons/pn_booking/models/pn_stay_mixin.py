from odoo import Command, api, fields, models

DEPOSIT_PERCENT = 0.3


class PnStayMixin(models.AbstractModel):
    """Stay details shared by quotes and customer invoices.

    Typing the dates and the number of adults fills the night and tourist tax
    lines: tourist tax is due per adult and per night.
    """

    _name = "pn.stay.mixin"
    _description = "Stay details of a quote or an invoice"

    pn_date_from = fields.Date(string="Arrival", copy=False)
    pn_date_to = fields.Date(string="Departure", copy=False)
    pn_nights = fields.Integer(string="Nights", compute="_compute_pn_nights")
    pn_adults = fields.Integer(string="Adults", copy=False)
    pn_children = fields.Integer(string="Children", copy=False)
    pn_guest_notes = fields.Text(string="Remarks", copy=False)
    # Guest contact details, edited on the document and stored on the contact.
    pn_partner_phone = fields.Char(
        string="Guest phone",
        compute="_compute_pn_partner_details",
        inverse="_inverse_pn_partner_details",
    )
    pn_partner_email = fields.Char(
        string="Guest e-mail",
        compute="_compute_pn_partner_details",
        inverse="_inverse_pn_partner_details",
    )
    pn_partner_street = fields.Char(
        string="Guest street",
        compute="_compute_pn_partner_details",
        inverse="_inverse_pn_partner_details",
    )
    pn_partner_zip = fields.Char(
        string="Guest ZIP",
        compute="_compute_pn_partner_details",
        inverse="_inverse_pn_partner_details",
    )
    pn_partner_city = fields.Char(
        string="Guest city",
        compute="_compute_pn_partner_details",
        inverse="_inverse_pn_partner_details",
    )

    @api.depends(
        "partner_id.phone",
        "partner_id.email",
        "partner_id.street",
        "partner_id.zip",
        "partner_id.city",
    )
    def _compute_pn_partner_details(self):
        for record in self:
            partner = record.partner_id
            record.pn_partner_phone = partner.phone
            record.pn_partner_email = partner.email
            record.pn_partner_street = partner.street
            record.pn_partner_zip = partner.zip
            record.pn_partner_city = partner.city

    def _inverse_pn_partner_details(self):
        for record in self.filtered("partner_id"):
            record.partner_id.write(
                {
                    "phone": record.pn_partner_phone,
                    "email": record.pn_partner_email,
                    "street": record.pn_partner_street,
                    "zip": record.pn_partner_zip,
                    "city": record.pn_partner_city,
                }
            )

    @api.depends("pn_date_from", "pn_date_to")
    def _compute_pn_nights(self):
        for record in self:
            record.pn_nights = record._pn_nights_from_dates()

    def _pn_nights_from_dates(self):
        self.ensure_one()
        if self.pn_date_from and self.pn_date_to:
            return max((self.pn_date_to - self.pn_date_from).days, 0)
        return 0

    # Hooks implemented by the models using the mixin

    def _pn_stay_editable(self):
        raise NotImplementedError

    def _pn_stay_lines(self):
        raise NotImplementedError

    def _pn_line_qty_field(self):
        raise NotImplementedError

    def _pn_stay_line_commands(self, product, qty):
        """Commands creating a line of ``product`` with the quantity ``qty``."""
        raise NotImplementedError

    def _pn_set_line_commands(self, product, qty):
        """Commands setting the quantity of the line of ``product``, or adding it."""
        self.ensure_one()
        qty_field = self._pn_line_qty_field()
        lines = self._pn_stay_lines()
        line = lines.filtered(lambda line: line.product_id == product)[:1]
        if not line:
            return self._pn_stay_line_commands(product, qty)
        if line[qty_field] == qty:
            return []
        return [Command.update(line.id, {qty_field: qty})]

    def _pn_stay_command_field(self):
        raise NotImplementedError

    def _pn_apply_stay(self):
        """Set night and tourist tax quantities from the dates and the adults."""
        self.ensure_one()
        if not self._pn_stay_editable() or not self.pn_adults:
            return
        night = self.env.ref("pn_base.product_night").product_variant_id
        tax = self.env.ref("pn_base.product_tourist_tax").product_variant_id
        qty_field = self._pn_line_qty_field()
        nights = self._pn_nights_from_dates()
        if not nights:
            night_line = self._pn_stay_lines().filtered(
                lambda line: line.product_id == night
            )[:1]
            nights = int(night_line[qty_field]) if night_line else 0
        if not nights:
            return
        commands = []
        if self._pn_nights_from_dates():
            commands += self._pn_set_line_commands(night, nights)
        commands += self._pn_set_line_commands(tax, self.pn_adults * nights)
        if commands:
            self[self._pn_stay_command_field()] = commands

    @api.onchange("pn_date_from", "pn_date_to", "pn_adults")
    def _onchange_pn_stay(self):
        for record in self:
            record._pn_apply_stay()
