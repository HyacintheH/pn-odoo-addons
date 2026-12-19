from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.pn_fin_dashboard_service import growth, previous_year


@tagged("post_install", "-at_install")
class TestFinDashboard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.service = cls.env["pn.fin.dashboard"]
        cls.night = cls.env.ref("pn_base.product_night").product_variant_id
        cls.tax = cls.env.ref("pn_base.product_tourist_tax").product_variant_id
        cls.service_product = cls.env.ref(
            "pn_base.product_cleaning_service"
        ).product_variant_id
        partner = cls.env["res.partner"]
        cls.c1 = partner.create({"name": "Test Customer 1"})
        cls.c2 = partner.create({"name": "Test Customer 2"})
        cls.s1 = partner.create({"name": "Test Supplier 1"})
        cls.s2 = partner.create({"name": "Test Supplier 2"})
        cls._move("out_invoice", cls.c1, date(2098, 3, 10), [(cls.night, 100)])
        cls._move(
            "out_invoice",
            cls.c1,
            date(2098, 3, 11),
            [(cls.night, 0.0), (cls.tax, 10)],
        )
        cls._move("out_invoice", cls.c2, date(2098, 3, 12), [(cls.night, 300)])
        cls._move("out_refund", cls.c2, date(2098, 3, 20), [(cls.night, 50)])
        cls._move("in_invoice", cls.s1, date(2098, 3, 5), [(cls.service_product, 80)])
        cls._move("in_invoice", cls.s2, date(2098, 3, 6), [(cls.service_product, 20)])
        cls._move("in_refund", cls.s1, date(2098, 3, 25), [(cls.service_product, 10)])
        cls._move("out_invoice", cls.c1, date(2097, 3, 10), [(cls.night, 100)])
        # A draft invoice must be ignored.
        cls._move(
            "out_invoice", cls.c1, date(2098, 3, 15), [(cls.night, 999)], post=False
        )

    @classmethod
    def _move(cls, move_type, partner, day, lines, **options):
        move = cls.env["account.move"].create(
            {
                "move_type": move_type,
                "partner_id": partner.id,
                "invoice_date": day,
                "invoice_date_due": options.get("due", day),
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "quantity": 1,
                            "price_unit": price,
                            "tax_ids": [(6, 0, [])],
                        },
                    )
                    for product, price in lines
                ],
            }
        )
        if options.get("post", True):
            move.action_post()
        return move

    def _data(self, date_from="2098-03-01", date_to="2098-03-31"):
        return self.service.get_dashboard_data(date_from, date_to)

    def test_totals_net_of_credit_notes(self):
        kpis = self._data()["kpis"]
        self.assertEqual(kpis["sales"], 350)
        self.assertEqual(kpis["purchases"], 90)
        self.assertEqual(kpis["margin"], 260)
        self.assertAlmostEqual(kpis["rate"], 74.29, places=2)

    def test_tourist_tax_is_not_revenue(self):
        kpis = self._data()["kpis"]
        self.assertEqual(kpis["tourist_tax"], 10)

    def test_growth_against_previous_year(self):
        kpis = self._data()["kpis"]
        self.assertEqual(kpis["sales_previous"], 100)
        self.assertEqual(kpis["sales_growth"], 250)

    def test_no_revenue_gives_no_rate_and_no_growth(self):
        kpis = self._data("2090-03-01", "2090-03-31")["kpis"]
        self.assertEqual(kpis["sales"], 0)
        self.assertIsNone(kpis["rate"])
        self.assertIsNone(kpis["sales_growth"])

    def test_rate_change_between_months(self):
        # March 2098 has a rate, February has no sales: nothing to compare.
        self.assertIsNone(self._data()["kpis"]["rate_change_month"])
        self.assertEqual(
            self.service._rate_change(
                {"sale": 100.0, "purchase": 20.0}, {"sale": 100.0, "purchase": 30.0}
            ),
            10.0,
        )
        self.assertIsNone(
            self.service._rate_change(
                {"sale": 0.0, "purchase": 0.0}, {"sale": 100.0, "purchase": 30.0}
            )
        )

    def test_growth_helpers(self):
        self.assertIsNone(growth(10, 0))
        self.assertEqual(growth(150, 100), 50)
        self.assertEqual(growth(50, 100), -50)
        self.assertEqual(previous_year(date(2096, 2, 29)), date(2095, 2, 28))

    def test_top_customers_and_alert(self):
        top = self._data()["top_customers"]
        self.assertEqual([row["name"] for row in top], [self.c2.name, self.c1.name])
        self.assertEqual(top[0]["amount"], 250)
        self.assertEqual(top[0]["count"], 2)
        self.assertAlmostEqual(sum(row["share"] for row in top), 100, places=1)
        self.assertTrue(top[0]["alert"])
        self.assertFalse(top[1]["alert"])

    def test_top_suppliers(self):
        top = self._data()["top_suppliers"]
        self.assertEqual(top[0]["name"], self.s1.name)
        self.assertEqual(top[0]["amount"], 70)
        self.assertEqual(top[1]["amount"], 20)

    def test_monthly_series_follows_the_selected_period(self):
        monthly = self._data()["monthly"]
        self.assertEqual([row["month"] for row in monthly], ["2098-03"])
        self.assertEqual(monthly[0]["sales"], 350)
        quarter = self._data("2098-01-15", "2098-03-31")["monthly"]
        self.assertEqual(
            [row["month"] for row in quarter], ["2098-01", "2098-02", "2098-03"]
        )
        self.assertEqual([row["sales"] for row in quarter], [0, 0, 350])

    def test_history_shows_the_same_period_in_previous_years(self):
        data = self.service.get_dashboard_data("2098-03-01", "2098-03-31", 2)
        self.assertEqual(data["history_years"], 2)
        history = data["history"]
        self.assertEqual([row["label"] for row in history], ["2098", "2097", "2096"])
        self.assertEqual(history[0]["sales"], 350)
        self.assertEqual(history[1]["sales"], 100)
        self.assertEqual(history[1]["date_from"], "2097-03-01")
        self.assertEqual(history[1]["date_to"], "2097-03-31")
        self.assertEqual(history[2]["sales"], 0)
        self.assertEqual(history[1]["monthly_sales"], [100])

    def test_history_has_as_many_months_as_the_period(self):
        history = self.service.get_dashboard_data("2098-01-01", "2098-03-31", 1)[
            "history"
        ]
        for row in history:
            self.assertEqual(len(row["monthly_sales"]), 3)
        self.assertEqual(history[1]["monthly_sales"], [0, 0, 100])

    def test_history_years_setting_and_limits(self):
        params = self.env["ir.config_parameter"].sudo()
        self.assertEqual(self.service._history_years(), 2)
        params.set_param("pn_fin_dashboard.history_years", "4")
        self.assertEqual(self.service._history_years(), 4)
        self.assertEqual(self.service._history_years(0), 0)
        self.assertEqual(self.service._history_years(99), 10)
        self.assertEqual(self.service._history_years(-3), 0)
        params.set_param("pn_fin_dashboard.history_years", "oops")
        self.assertEqual(self.service._history_years(), 2)
        data = self.service.get_dashboard_data("2098-03-01", "2098-03-31", 0)
        self.assertEqual(len(data["history"]), 1)

    def test_open_amounts_and_overdue(self):
        before = self._data()["kpis"]
        self._move("out_invoice", self.c1, date(2020, 1, 10), [(self.night, 40)])
        after = self._data()["kpis"]
        self.assertEqual(
            after["receivable"]["amount"] - before["receivable"]["amount"], 40
        )
        self.assertEqual(
            after["overdue_customers"]["count"] - before["overdue_customers"]["count"],
            1,
        )

    def test_report_matches_service(self):
        rows = self.env["pn.fin.report"]._read_group(
            [("date", ">=", "2098-03-01"), ("date", "<=", "2098-03-31")],
            ["kind"],
            ["amount:sum"],
        )
        totals = dict(rows)
        self.assertEqual(totals["sale"], 350)
        self.assertEqual(totals["purchase"], 90)
        self.assertEqual(totals["tourist_tax"], 10)

    def test_presets(self):
        keys = [preset["key"] for preset in self.service.period_presets()]
        self.assertEqual(
            keys,
            [
                "this_month",
                "last_month",
                "this_quarter",
                "ytd",
                "last_12_months",
                "full_year",
                "next_6_months",
            ],
        )

    def test_access_is_restricted(self):
        user = new_test_user(self.env, login="pn_plain_user", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.service.with_user(user).get_dashboard_data("2098-03-01", "2098-03-31")

    def test_menu_and_action_exist(self):
        self.assertTrue(self.env.ref("pn_fin_dashboard.menu_pn_fin_dashboard"))
        action = self.env.ref("pn_fin_dashboard.pn_fin_dashboard_action")
        self.assertEqual(action.tag, "pn_fin_dashboard")


@tagged("post_install", "-at_install")
class TestForecastAndAverage(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.service = cls.env["pn.fin.dashboard"]
        cls.env.ref("pn_base.product_night").list_price = 100
        cls.direct = cls.env.ref("pn_booking.channel_direct")
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.platform = cls.env["res.partner"].create({"name": "Test Platform"})
        cls.guest = cls.env["res.partner"].create({"name": "Test Guest"})
        cls.airbnb.write(
            {
                "partner_id": cls.platform.id,
                "commission_rate": 10.0,
                "payment_fee_rate": 0.0,
                "tourist_tax_by_platform": True,
            }
        )

    def _booking(self, channel, start, end, **vals):
        return self.env["pn.booking"].create(
            {
                "channel_id": channel.id,
                "partner_id": self.guest.id,
                "date_from": start,
                "date_to": end,
                "state": "confirmed",
                "cleaning_hours": 0,
                **vals,
            }
        )

    def _data(self, date_from="2098-06-01", date_to="2098-06-30"):
        return self.service.get_dashboard_data(date_from, date_to)

    def test_report_counts_the_nights_once_per_stay(self):
        self._booking(self.airbnb, date(2098, 7, 10), date(2098, 7, 13))
        self.env.flush_all()
        rows = self.env["pn.fin.report"]._read_group(
            [("date", ">=", "2098-07-01"), ("date", "<=", "2098-07-31")],
            ["kind"],
            ["nights:sum"],
        )
        nights = dict(rows)
        self.assertEqual(nights["sale"], 3)
        self.assertEqual(sum(nights.values()), 3)

    def test_forecast_is_separated_from_the_realised_figures(self):
        self._booking(self.airbnb, date(2098, 6, 10), date(2098, 6, 12))
        data = self._data()
        kpis = data["kpis"]
        self.assertEqual(kpis["sales"], 0)
        self.assertEqual(kpis["forecast"]["sales"], 200)
        # 10 % commission, no cleaning.
        self.assertEqual(kpis["forecast"]["purchases"], 20)
        self.assertEqual(kpis["forecast"]["margin"], 180)
        self.assertEqual(kpis["forecast"]["landing_sales"], 200)
        self.assertEqual(kpis["forecast"]["adr"], 100)
        self.assertEqual(data["top_customers"], [])
        month = data["monthly"][-1]
        self.assertEqual(month["month"], "2098-06")
        self.assertEqual(month["sales"], 0)
        self.assertEqual(month["forecast_sales"], 200)
        self.assertEqual(month["forecast_purchases"], 20)

    def test_posting_moves_the_forecast_to_the_realised_figures(self):
        booking = self._booking(
            self.airbnb, date(2098, 6, 10), date(2098, 6, 12), amount_gross=240
        )
        booking.invoice_id.action_post()
        kpis = self._data()["kpis"]
        self.assertEqual(kpis["sales"], 240)
        self.assertEqual(kpis["forecast"]["sales"], 0)
        self.assertEqual(kpis["forecast"]["landing_sales"], 240)

    def test_average_night_price_by_channel(self):
        self._booking(
            self.airbnb,
            date(2098, 6, 1),
            date(2098, 6, 4),
            amount_gross=300,
            amount_net=240,
            commission=40,
            transaction_fee=20,
        )
        self._booking(
            self.direct, date(2098, 6, 10), date(2098, 6, 11), amount_gross=140
        )
        # Not counted: no amount, cancelled, other period.
        self._booking(self.airbnb, date(2098, 6, 20), date(2098, 6, 22))
        self._booking(
            self.airbnb,
            date(2098, 6, 24),
            date(2098, 6, 26),
            amount_gross=999,
            state="cancelled",
        )
        self._booking(self.airbnb, date(2098, 8, 1), date(2098, 8, 3), amount_gross=999)
        data = self._data()
        self.assertEqual(data["kpis"]["adr_nights"], 4)
        self.assertEqual(data["kpis"]["adr"], 110)
        rows = {row["channel"]: row for row in data["adr_channels"]}
        airbnb = rows[self.airbnb.name]
        self.assertEqual((airbnb["nights"], airbnb["adr"]), (3, 100))
        self.assertEqual(airbnb["charges_per_night"], 20)
        self.assertEqual(airbnb["net_per_night"], 80)
        self.assertFalse(airbnb["to_check"])
        direct = rows[self.direct.name]
        self.assertEqual(direct["adr"], 140)
        self.assertIsNone(direct["net_per_night"])

    def test_no_stay_gives_no_average(self):
        data = self._data("2090-06-01", "2090-06-30")
        self.assertIsNone(data["kpis"]["adr"])
        self.assertIsNone(data["kpis"]["adr_growth"])
        self.assertEqual(data["adr_channels"], [])
        self.assertIsNone(data["kpis"]["forecast"]["adr"])

    def test_channel_without_rates_is_flagged(self):
        booking = self._booking(
            self.env.ref("pn_channel_ical.channel_booking"),
            date(2098, 6, 1),
            date(2098, 6, 2),
            amount_gross=100,
        )
        self.assertTrue(booking)
        rows = self._data()["adr_channels"]
        self.assertTrue(rows[0]["to_check"])
