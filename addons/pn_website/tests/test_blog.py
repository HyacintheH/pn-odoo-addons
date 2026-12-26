from odoo.tests import HttpCase, tagged

from ..hooks import set_blog


@tagged("post_install", "-at_install")
class TestBlog(HttpCase):
    def setUp(self):
        super().setUp()
        self.env["res.lang"]._activate_lang("fr_FR")
        set_blog(self.env)
        self.blog = self.env.ref("website_blog.blog_blog_1")

    def test_blog_of_the_rental(self):
        self.assertEqual(self.blog.with_context(lang="en_US").name, "Around Sées")
        self.assertEqual(self.blog.with_context(lang="fr_FR").name, "Autour de Sées")
        self.assertEqual(self.url_open("/blog").status_code, 200)

    def test_menu_before_the_booking_page(self):
        menus = self.env["website.menu"].search([("url", "=", "/blog")])
        self.assertTrue(menus)
        self.assertEqual(set(menus.mapped("sequence")), {55})
