from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestBookingPage(HttpCase):
    """Texts of the booking form must be translatable terms of their own."""

    def setUp(self):
        super().setUp()
        self.env["ir.config_parameter"].sudo().set_param("pn_website.booking_open", "1")

    def test_labels_hold_plain_text(self):
        page = self.url_open("/reserver").text
        self.assertIn(">I accept the rental terms.</label>", page)
        self.assertIn(
            ">Add the recording studio (house and studio package).</label>", page
        )
        self.assertIn("/conditions-de-location", page)

    def test_messages_are_blocks(self):
        page = self.url_open("/reserver").text
        for name in ("terms", "dates", "nights", "guests", "price", "price_studio"):
            self.assertIn(f'<div id="pn_msg_{name}">', page)

    def test_calendar_comes_before_the_form(self):
        page = self.url_open("/reserver").text
        self.assertLess(page.index("pn_calendar_grid"), page.index("pn_booking_form"))
