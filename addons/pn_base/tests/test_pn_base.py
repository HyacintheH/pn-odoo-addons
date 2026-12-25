from odoo.tests import TransactionCase, tagged

SALE_XMLIDS = [
    "product_night",
    "product_cleaning_fee",
    "product_tourist_tax",
    "product_linen",
    "product_studio",
]
PURCHASE_XMLIDS = [
    "product_cleaning_service",
    "product_laundry",
    "product_energy",
    "product_supplies",
]


@tagged("post_install", "-at_install")
class TestPnBase(TransactionCase):
    def _product(self, xmlid):
        return self.env.ref(f"pn_base.{xmlid}")

    def test_dependencies_installed(self):
        modules = self.env["ir.module.module"].search(
            [
                ("name", "in", ["sale_management", "purchase", "hr_attendance"]),
                ("state", "=", "installed"),
            ]
        )
        self.assertEqual(len(modules), 3)

    def test_products_are_untaxed_services(self):
        for xmlid in SALE_XMLIDS + PURCHASE_XMLIDS:
            product = self._product(xmlid)
            with self.subTest(xmlid=xmlid):
                self.assertEqual(product.type, "service")
                self.assertFalse(product.taxes_id)
                self.assertFalse(product.supplier_taxes_id)
                self.assertEqual(product.list_price, 0)

    def test_sale_and_purchase_flags(self):
        for xmlid in SALE_XMLIDS:
            with self.subTest(xmlid=xmlid):
                self.assertTrue(self._product(xmlid).sale_ok)
                self.assertFalse(self._product(xmlid).purchase_ok)
        for xmlid in PURCHASE_XMLIDS:
            with self.subTest(xmlid=xmlid):
                self.assertFalse(self._product(xmlid).sale_ok)
                self.assertTrue(self._product(xmlid).purchase_ok)

    def _create_order(self):
        partner = self.env["res.partner"].create({"name": "Test guest"})
        lines = [
            (self._product("product_night"), 2, 100.0),
            (self._product("product_cleaning_fee"), 1, 40.0),
            (self._product("product_tourist_tax"), 8, 1.5),
        ]
        order = self.env["sale.order"].create(
            {
                "partner_id": partner.id,
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.product_variant_id.id,
                            "product_uom_qty": qty,
                            "price_unit": price,
                        },
                    )
                    for product, qty, price in lines
                ],
            }
        )
        return order

    def test_quote_has_no_vat(self):
        order = self._create_order()
        self.assertEqual(order.amount_tax, 0)
        self.assertAlmostEqual(order.amount_total, 252.0)
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_invoice_has_no_vat(self):
        order = self._create_order()
        order.action_confirm()
        wizard = (
            self.env["sale.advance.payment.inv"]
            .with_context(active_model="sale.order", active_ids=order.ids)
            .create({"advance_payment_method": "delivered"})
        )
        wizard.create_invoices()
        invoice = order.invoice_ids
        self.assertEqual(len(invoice), 1)
        self.assertFalse(invoice.invoice_line_ids.tax_ids)
        self.assertEqual(invoice.amount_tax, 0)
        self.assertAlmostEqual(invoice.amount_total, 252.0)
