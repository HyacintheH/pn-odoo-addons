from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError

SALE_TYPES = ["out_invoice", "out_refund"]
PURCHASE_TYPES = ["in_invoice", "in_refund"]
THRESHOLD_PARAM = "pn_fin_dashboard.concentration_threshold"
DEFAULT_THRESHOLD = 30.0
TOP_LIMIT = 10


def growth(current, previous):
    """Percentage of change, None when there is nothing to compare with."""
    if not previous:
        return None
    return round((current - previous) / abs(previous) * 100, 2)


def previous_year(day):
    """Same day one year earlier, the 29th of February becoming the 28th."""
    return day - relativedelta(years=1)


class PnFinDashboard(models.AbstractModel):
    _name = "pn.fin.dashboard"
    _description = "Financial dashboard service"

    # Helpers

    def _check_access(self):
        if self.env.su:
            return
        user = self.env.user
        if not (
            user.has_group("account.group_account_readonly")
            or user.has_group("base.group_system")
        ):
            raise AccessError(
                self.env._("You are not allowed to see the financial dashboard.")
            )

    def _company_domain(self):
        return [("company_id", "in", self.env.companies.ids)]

    def _period_domain(self, date_from, date_to):
        return self._company_domain() + [
            ("date", ">=", date_from),
            ("date", "<=", date_to),
        ]

    @api.model
    def _threshold(self):
        value = self.env["ir.config_parameter"].sudo().get_param(THRESHOLD_PARAM)
        try:
            return float(value) if value else DEFAULT_THRESHOLD
        except ValueError:
            return DEFAULT_THRESHOLD

    def _totals(self, date_from, date_to):
        rows = self.env["pn.fin.report"]._read_group(
            self._period_domain(date_from, date_to), ["kind"], ["amount:sum"]
        )
        totals = {"sale": 0.0, "tourist_tax": 0.0, "purchase": 0.0}
        for kind, amount in rows:
            totals[kind] = amount
        return totals

    def _move_domain(self, types, date_from, date_to):
        return [
            ("move_type", "in", types),
            ("state", "=", "posted"),
            ("invoice_date", ">=", date_from),
            ("invoice_date", "<=", date_to),
        ] + self._company_domain()

    def _open_domain(self, types, today=None):
        domain = [
            ("move_type", "in", types),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
        ] + self._company_domain()
        if today:
            domain.append(("invoice_date_due", "<", today))
        return domain

    def _open_amount(self, types, today=None):
        """Remaining amount and number of unsettled invoices, credit notes netted."""
        rows = self.env["account.move"]._read_group(
            self._open_domain(types, today),
            ["move_type"],
            ["amount_residual:sum", "__count"],
        )
        amount = 0.0
        count = 0
        for move_type, residual, number in rows:
            if move_type.endswith("_refund"):
                amount -= residual
            else:
                amount += residual
            count += number
        return {"amount": amount, "count": count}

    def _cash(self, date_from, date_to):
        rows = self.env["account.payment"]._read_group(
            self._company_domain()
            + [
                ("state", "in", ["in_process", "paid"]),
                ("date", ">=", date_from),
                ("date", "<=", date_to),
            ],
            ["payment_type"],
            ["amount_company_currency_signed:sum"],
        )
        cash = {"inbound": 0.0, "outbound": 0.0}
        for payment_type, amount in rows:
            cash[payment_type] = abs(amount)
        return cash

    def _top(self, kind, date_from, date_to, total):
        threshold = self._threshold()
        rows = self.env["pn.fin.report"]._read_group(
            self._period_domain(date_from, date_to) + [("kind", "=", kind)],
            ["partner_id"],
            ["amount:sum", "move_id:count_distinct"],
            order="amount:sum desc",
            limit=TOP_LIMIT,
        )
        top = []
        for partner, amount, count in rows:
            share = round(amount / total * 100, 2) if total else 0.0
            top.append(
                {
                    "partner_id": partner.id or False,
                    "name": partner.display_name or "-",
                    "amount": amount,
                    "count": count,
                    "share": share,
                    "alert": share > threshold,
                }
            )
        return top

    def _monthly(self, date_to):
        start = date_to.replace(day=1) - relativedelta(months=11)
        end = date_to + relativedelta(day=31)
        rows = self.env["pn.fin.report"]._read_group(
            self._company_domain() + [("date", ">=", start), ("date", "<=", end)],
            ["date:month", "kind"],
            ["amount:sum"],
        )
        by_month = {}
        for month, kind, amount in rows:
            by_month.setdefault(month, {"sale": 0.0, "purchase": 0.0})
            if kind in ("sale", "purchase"):
                by_month[month][kind] = amount
        result = []
        for index in range(12):
            month = start + relativedelta(months=index)
            sales = by_month.get(month, {}).get("sale", 0.0)
            purchases = by_month.get(month, {}).get("purchase", 0.0)
            margin = sales - purchases
            result.append(
                {
                    "month": month.strftime("%Y-%m"),
                    "sales": sales,
                    "purchases": purchases,
                    "margin": margin,
                    "rate": round(margin / sales * 100, 2) if sales else None,
                }
            )
        return result

    def _yoy(self, date_to):
        year = date_to.year
        rows = self.env["pn.fin.report"]._read_group(
            self._company_domain()
            + [
                ("kind", "=", "sale"),
                ("date", ">=", date(year - 1, 1, 1)),
                ("date", "<=", date(year, 12, 31)),
            ],
            ["date:month"],
            ["amount:sum"],
        )
        sales = {month: amount for month, amount in rows}
        return {
            "year": year,
            "current": [sales.get(date(year, m, 1), 0.0) for m in range(1, 13)],
            "previous": [sales.get(date(year - 1, m, 1), 0.0) for m in range(1, 13)],
        }

    # Public API

    @api.model
    def period_presets(self):
        today = fields.Date.context_today(self)
        month_start = today.replace(day=1)
        quarter_start = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        last_month_start = month_start - relativedelta(months=1)
        presets = [
            ("this_month", self.env._("This month"), month_start, today),
            (
                "last_month",
                self.env._("Last month"),
                last_month_start,
                month_start - relativedelta(days=1),
            ),
            ("this_quarter", self.env._("This quarter"), quarter_start, today),
            ("ytd", self.env._("This year"), date(today.year, 1, 1), today),
            (
                "last_12_months",
                self.env._("Last 12 months"),
                month_start - relativedelta(months=11),
                today,
            ),
        ]
        return [
            {
                "key": key,
                "label": label,
                "date_from": fields.Date.to_string(start),
                "date_to": fields.Date.to_string(end),
            }
            for key, label, start, end in presets
        ]

    @api.model
    def get_dashboard_data(self, date_from, date_to):
        self._check_access()
        date_from = fields.Date.to_date(date_from)
        date_to = fields.Date.to_date(date_to)
        today = fields.Date.context_today(self)
        current = self._totals(date_from, date_to)
        before = self._totals(previous_year(date_from), previous_year(date_to))
        month_start = date_to.replace(day=1)
        month_now = self._totals(month_start, date_to)
        month_before = self._totals(
            month_start - relativedelta(months=1), date_to - relativedelta(months=1)
        )
        sales = current["sale"]
        purchases = current["purchase"]
        margin = sales - purchases
        company = self.env.company
        return {
            "currency": company.currency_id.name,
            "date_from": fields.Date.to_string(date_from),
            "date_to": fields.Date.to_string(date_to),
            "threshold": self._threshold(),
            "kpis": {
                "sales": sales,
                "purchases": purchases,
                "margin": margin,
                "rate": round(margin / sales * 100, 2) if sales else None,
                "tourist_tax": current["tourist_tax"],
                "sales_growth": growth(sales, before["sale"]),
                "purchases_growth": growth(purchases, before["purchase"]),
                "sales_previous": before["sale"],
                "purchases_previous": before["purchase"],
                "sales_growth_month": growth(month_now["sale"], month_before["sale"]),
                "receivable": self._open_amount(SALE_TYPES),
                "payable": self._open_amount(PURCHASE_TYPES),
                "overdue_customers": self._open_amount(SALE_TYPES, today),
                "overdue_suppliers": self._open_amount(PURCHASE_TYPES, today),
                "cash": self._cash(date_from, date_to),
            },
            "monthly": self._monthly(date_to),
            "yoy": self._yoy(date_to),
            "top_customers": self._top("sale", date_from, date_to, sales),
            "top_suppliers": self._top("purchase", date_from, date_to, purchases),
            "domains": {
                "sales": self._move_domain(SALE_TYPES, date_from, date_to),
                "purchases": self._move_domain(PURCHASE_TYPES, date_from, date_to),
                "receivable": self._open_domain(SALE_TYPES),
                "payable": self._open_domain(PURCHASE_TYPES),
                "overdue": self._open_domain(SALE_TYPES + PURCHASE_TYPES, today),
            },
        }
