from datetime import date

from odoo.tests import Form, TransactionCase, tagged

EXAMPLE_IBAN = "FR7630006000011234567890189"


@tagged("post_install", "-at_install")
class TestStayDocuments(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.guest = cls.env["res.partner"].create({"name": "Test Guest"})
        cls.night = cls.env.ref("pn_base.product_night").product_variant_id
        cls.tax = cls.env.ref("pn_base.product_tourist_tax").product_variant_id
        company_partner = cls.env.company.partner_id
        cls.bank = cls.env["res.partner.bank"].create(
            {
                "partner_id": company_partner.id,
                "acc_number": EXAMPLE_IBAN,
                "acc_holder_name": "Example Holder",
            }
        )

    def _qty(self, lines, product, field):
        matching = lines.filtered(lambda line: line.product_id == product)
        return sum(matching.mapped(field))

    def _quote(self, adults=2, start=date(2098, 3, 1), end=date(2098, 3, 4)):
        form = Form(self.env["sale.order"])
        form.partner_id = self.guest
        form.pn_date_from = start
        form.pn_date_to = end
        form.pn_adults = adults
        return form.save()

    def _invoice(self, adults=2):
        moves = self.env["account.move"]
        move_model = moves.with_context(default_move_type="out_invoice")
        form = Form(move_model)
        form.partner_id = self.guest
        form.pn_date_from = date(2098, 3, 1)
        form.pn_date_to = date(2098, 3, 4)
        form.pn_adults = adults
        return form.save()

    def test_quote_tourist_tax_follows_adults_and_nights(self):
        order = self._quote()
        self.assertEqual(order.pn_nights, 3)
        self.assertEqual(self._qty(order.order_line, self.night, "product_uom_qty"), 3)
        self.assertEqual(self._qty(order.order_line, self.tax, "product_uom_qty"), 6)
        with Form(order) as form:
            form.pn_adults = 3
        self.assertEqual(self._qty(order.order_line, self.tax, "product_uom_qty"), 9)
        with Form(order) as form:
            form.pn_date_to = date(2098, 3, 5)
        self.assertEqual(self._qty(order.order_line, self.night, "product_uom_qty"), 4)
        self.assertEqual(self._qty(order.order_line, self.tax, "product_uom_qty"), 12)

    def test_quote_without_adults_is_left_alone(self):
        order = self._quote(adults=0)
        self.assertFalse(
            order.order_line.filtered(lambda line: line.product_id == self.tax)
        )
        with Form(order) as form:
            with form.order_line.new() as line:
                line.product_id = self.tax
                line.product_uom_qty = 5
        self.assertEqual(self._qty(order.order_line, self.tax, "product_uom_qty"), 5)

    def test_invoice_tourist_tax_follows_adults_and_nights(self):
        move = self._invoice()
        self.assertEqual(self._qty(move.invoice_line_ids, self.night, "quantity"), 3)
        self.assertEqual(self._qty(move.invoice_line_ids, self.tax, "quantity"), 6)
        with Form(move) as form:
            form.pn_adults = 3
        self.assertEqual(self._qty(move.invoice_line_ids, self.tax, "quantity"), 9)

    def test_deposit_checkbox_drives_payment_terms(self):
        order = self._quote()
        self.assertFalse(order.pn_deposit)
        with Form(order) as form:
            form.pn_deposit = True
        self.assertTrue(order.require_payment)
        self.assertAlmostEqual(order.prepayment_percent, 0.3)
        with Form(order) as form:
            form.pn_deposit = False
        self.assertFalse(order.require_payment)
        order.write({"pn_deposit": True})
        self.assertTrue(order.require_payment)
        self.assertAlmostEqual(order.prepayment_percent, 0.3)

    def test_quote_pdf_shows_bank_details_only_with_deposit(self):
        order = self._quote()
        report = "sale.action_report_saleorder"
        html = self.env["ir.actions.report"]._render_qweb_html(report, order.ids)[0]
        self.assertNotIn(EXAMPLE_IBAN, html.decode())
        self.assertNotIn("pn_deposit", html.decode())
        self.assertIn("pn_stay", html.decode())
        order.pn_deposit = True
        html = self.env["ir.actions.report"]._render_qweb_html(report, order.ids)[0]
        self.assertIn(EXAMPLE_IBAN, html.decode())
        self.assertIn("pn_deposit", html.decode())

    def test_invoice_pdf_always_shows_bank_details(self):
        move = self._invoice()
        report = "account.account_invoices"
        html = self.env["ir.actions.report"]._render_qweb_html(report, move.ids)[0]
        self.assertIn(EXAMPLE_IBAN, html.decode())
        self.assertIn("pn_stay", html.decode())

    def test_booking_quote_fills_stay_and_deposit(self):
        booking = self.env["pn.booking"].create(
            {
                "channel_id": self.env.ref("pn_booking.channel_direct").id,
                "partner_id": self.guest.id,
                "date_from": date(2098, 6, 1),
                "date_to": date(2098, 6, 3),
                "adults": 2,
                "children": 1,
                "price_night": 100,
                "state": "draft",
            }
        )
        booking.action_create_quote()
        order = booking.sale_order_id
        self.assertEqual(order.pn_date_from, date(2098, 6, 1))
        self.assertEqual(order.pn_adults, 2)
        self.assertEqual(order.pn_children, 1)
        self.assertTrue(order.pn_deposit)
        self.assertTrue(order.require_payment)

    def test_invoice_from_quote_keeps_stay(self):
        order = self._quote()
        order.pn_children = 1
        order.pn_guest_notes = "Late arrival"
        order.action_confirm()
        invoice = order._create_invoices()
        self.assertEqual(invoice.pn_adults, 2)
        self.assertEqual(invoice.pn_children, 1)
        self.assertEqual(invoice.pn_guest_notes, "Late arrival")

    def test_guest_details_are_written_to_the_contact(self):
        order = self._quote()
        with Form(order) as form:
            form.pn_partner_phone = "+33 1 99 00 00 00"
            form.pn_partner_city = "Exampleville"
        self.assertEqual(self.guest.phone, "+33 1 99 00 00 00")
        self.assertEqual(self.guest.city, "Exampleville")
