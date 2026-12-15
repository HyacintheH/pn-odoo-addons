from odoo import fields, models, tools


class PnFinReport(models.Model):
    _name = "pn.fin.report"
    _description = "Financial report"
    _auto = False
    _order = "date desc, id desc"

    date = fields.Date(readonly=True)
    move_id = fields.Many2one("account.move", string="Invoice", readonly=True)
    move_type = fields.Char(readonly=True)
    partner_id = fields.Many2one("res.partner", readonly=True)
    company_id = fields.Many2one("res.company", readonly=True)
    account_id = fields.Many2one("account.account", readonly=True)
    account_type = fields.Char(readonly=True)
    product_id = fields.Many2one("product.product", readonly=True)
    kind = fields.Selection(
        string="Type",
        selection=[
            ("sale", "Sales"),
            ("tourist_tax", "Tourist tax"),
            ("purchase", "Purchases"),
        ],
        readonly=True,
    )
    is_forecast = fields.Boolean(
        readonly=True,
        help="Draft invoice standing for a stay not yet paid.",
    )
    nights = fields.Integer(
        readonly=True,
        help="Nights sold by the stay invoice, counted once on its first "
        "non-tax line, so that sums are not multiplied by the number of lines.",
    )
    currency_id = fields.Many2one("res.currency", readonly=True)
    amount = fields.Monetary(
        currency_field="currency_id",
        readonly=True,
        help="Signed amount excluding tax, in the company currency: "
        "credit notes count negatively.",
    )

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(
            f"""
            CREATE OR REPLACE VIEW {self._table} AS (
                SELECT aml.id AS id,
                       COALESCE(am.invoice_date, am.date) AS date,
                       aml.move_id AS move_id,
                       am.move_type AS move_type,
                       am.commercial_partner_id AS partner_id,
                       aml.company_id AS company_id,
                       aml.account_id AS account_id,
                       aa.account_type AS account_type,
                       aml.product_id AS product_id,
                       CASE
                           WHEN am.move_type IN ('out_invoice', 'out_refund') THEN
                               CASE WHEN pp.product_tmpl_id = tt.res_id
                                    THEN 'tourist_tax' ELSE 'sale' END
                           ELSE 'purchase'
                       END AS kind,
                       am.pn_forecast AS is_forecast,
                       CASE
                           WHEN am.move_type = 'out_invoice' AND fl.id IS NOT NULL
                           THEN COALESCE(pb.nights, 0)
                           ELSE 0
                       END AS nights,
                       cmp.currency_id AS currency_id,
                       CASE
                           WHEN am.move_type IN ('out_invoice', 'out_refund')
                           THEN -aml.balance
                           ELSE aml.balance
                       END AS amount
                FROM account_move_line aml
                JOIN account_move am ON am.id = aml.move_id
                JOIN account_account aa ON aa.id = aml.account_id
                JOIN res_company cmp ON cmp.id = aml.company_id
                LEFT JOIN product_product pp ON pp.id = aml.product_id
                LEFT JOIN (
                    SELECT res_id FROM ir_model_data
                    WHERE module = 'pn_base'
                      AND name = 'product_tourist_tax'
                      AND model = 'product.template'
                ) tt ON TRUE
                LEFT JOIN (
                    SELECT invoice_id, SUM(nights) AS nights
                    FROM pn_booking
                    WHERE invoice_id IS NOT NULL
                    GROUP BY invoice_id
                ) pb ON pb.invoice_id = am.id
                LEFT JOIN (
                    SELECT l.move_id, MIN(l.id) AS id
                    FROM account_move_line l
                    LEFT JOIN product_product p ON p.id = l.product_id
                    WHERE l.display_type = 'product'
                      AND (p.product_tmpl_id IS NULL
                           OR p.product_tmpl_id NOT IN (
                               SELECT res_id FROM ir_model_data
                               WHERE module = 'pn_base'
                                 AND name = 'product_tourist_tax'
                                 AND model = 'product.template'))
                    GROUP BY l.move_id
                ) fl ON fl.id = aml.id
                WHERE (am.state = 'posted'
                       OR (am.state = 'draft' AND am.pn_forecast))
                  AND am.move_type IN
                      ('out_invoice', 'out_refund', 'in_invoice', 'in_refund')
                  AND aml.display_type = 'product'
            )
            """
        )
