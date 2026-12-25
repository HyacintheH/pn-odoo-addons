from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestBedrooms(HttpCase):
    def test_home_details_the_bedrooms(self):
        page = self.url_open("/").text
        self.assertIn("Two bedrooms, each with a queen-size double bed", page)
        self.assertIn("One bedroom with two single beds", page)
        self.assertIn("A baby cot on request", page)

    def test_faq_details_the_beds(self):
        page = self.url_open("/faq").text
        self.assertIn("two with a queen-size double bed", page)
