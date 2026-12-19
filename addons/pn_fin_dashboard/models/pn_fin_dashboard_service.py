from datetime import date

from dateutil.relativedelta import relativedelta
from odoo import api, fields, models
from odoo.exceptions import AccessError

SALE_TYPES = ["out_invoice", "out_refund"]
PURCHASE_TYPES = ["in_invoice", "in_refund"]
THRESHOLD_PARAM = "pn_fin_dashboard.concentration_threshold"
DEFAULT_THRESHOLD = 30.0
HISTORY_PARAM = "pn_fin_dashboard.history_years"
DEFAULT_HISTORY = 2
MAX_HISTORY = 10
TOP_LIMIT = 10


def growth(current, previous):
    """Percentage of change, None when there is nothing to compare with."""
    if not previous:
        return None
    return round((current - previous) / abs(previous) * 100, 2)


def shift_years(day, years):
    """Same day ``years`` earlier, the 29th of February becoming the 28th."""
    return day - relativedelta(years=years)


def previous_year(day):
    """Same day one year earlier."""
    return shift_years(day, 1)


def month_starts(start, end):
    """First day of every month touched by the period."""
    month = start.replace(day=1)
    months = []
    while month <= end:
        months.append(month)
        month += relativedelta(months=1)
    return months


def period_label(start, end):
    """Year of a period, or both years when it straddles a year end."""
    if start.year == end.year:
        return str(end.year)
    return f"{start.year}-{end.year}"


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
            ("is_forecast", "=", False),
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

    @staticmethod
    def _rate_change(now, before):
        """Change of the profitability between two periods, in points."""
        rates = [
            (totals["sale"] - totals["purchase"]) / totals["sale"] * 100
            if totals["sale"]
            else None
            for totals in (now, before)
        ]
        if None in rates:
            return None
        return round(rates[0] - rates[1], 2)

    def _forecast_domain(self, date_from, date_to):
        return [
            ("pn_forecast", "=", True),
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

    def _monthly_series(self, start, end):
        """Realised sales and purchases of every month of the period."""
        rows = self.env["pn.fin.report"]._read_group(
            self._period_domain(start, end),
            ["date:month", "kind"],
            ["amount:sum"],
        )
        by_month = {}
        for month, kind, amount in rows:
            by_month.setdefault(month, {"sale": 0.0, "purchase": 0.0})
            if kind in ("sale", "purchase"):
                by_month[month][kind] = amount
        return [(month, by_month.get(month, {})) for month in month_starts(start, end)]

    def _monthly(self, date_from, date_to):
        forecast = self._forecast_by_month(date_from, date_to)
        return [
            self._month_row(month, realised, forecast.get(month, {}))
            for month, realised in self._monthly_series(date_from, date_to)
        ]

    @staticmethod
    def _month_row(month, realised, expected):
        sales = realised.get("sale", 0.0)
        purchases = realised.get("purchase", 0.0)
        margin = sales - purchases
        return {
            "month": month.strftime("%Y-%m"),
            "sales": sales,
            "purchases": purchases,
            "forecast_sales": expected.get("sales", 0.0),
            "forecast_purchases": expected.get("purchases", 0.0),
            "margin": margin,
            "rate": round(margin / sales * 100, 2) if sales else None,
        }

    # Same period in the previous years

    def _history_years(self, history=None):
        """Number of previous years shown: the argument, else the setting."""
        if history is None:
            value = self.env["ir.config_parameter"].sudo().get_param(HISTORY_PARAM)
            try:
                history = int(float(value)) if value else DEFAULT_HISTORY
            except ValueError:
                history = DEFAULT_HISTORY
        return max(0, min(int(history), MAX_HISTORY))

    def _year_figures(self, date_from, date_to, shift):
        """Figures of the selected period, ``shift`` years earlier."""
        start = shift_years(date_from, shift)
        end = shift_years(date_to, shift)
        totals = self._totals(start, end)
        sales = totals["sale"]
        purchases = totals["purchase"]
        margin = sales - purchases
        series = self._monthly_series(start, end)
        cash = self._cash(start, end)
        adr = self._adr(start, end)
        return {
            "label": period_label(start, end),
            "date_from": fields.Date.to_string(start),
            "date_to": fields.Date.to_string(end),
            "sales": sales,
            "purchases": purchases,
            "margin": margin,
            "rate": round(margin / sales * 100, 2) if sales else None,
            "tourist_tax": totals["tourist_tax"],
            "adr": adr["value"],
            "nights": adr["nights"],
            "cash_in": cash["inbound"],
            "cash_out": cash["outbound"],
            "monthly_sales": [row.get("sale", 0.0) for _month, row in series],
            "monthly_margin": [
                row.get("sale", 0.0) - row.get("purchase", 0.0)
                for _month, row in series
            ],
        }

    def _history(self, date_from, date_to, years):
        return [
            self._year_figures(date_from, date_to, shift) for shift in range(years + 1)
        ]

    # Forecast

    def _forecast_bookings(self, date_from, date_to):
        """Bookings whose forecast invoice is dated in the period, with revenue."""
        rows = self.env["pn.fin.report"]._read_group(
            self._company_domain()
            + [
                ("is_forecast", "=", True),
                ("kind", "=", "sale"),
                ("date", ">=", date_from),
                ("date", "<=", date_to),
            ],
            ["move_id"],
            ["amount:sum"],
        )
        revenue = {move.id: amount for move, amount in rows}
        bookings = (
            self.env["pn.booking"].sudo().search([("invoice_id", "in", list(revenue))])
        )
        return [(booking, revenue[booking.invoice_id.id]) for booking in bookings]

    def _forecast_charges(self, booking, revenue):
        """Estimated commission, payment fee and cleaning of a forecast stay."""
        channel = booking.channel_id
        rate = channel.commission_rate + channel.payment_fee_rate
        return revenue * rate / 100 + booking.cleaning_cost

    def _forecast_by_month(self, date_from, date_to):
        months = {}
        for booking, revenue in self._forecast_bookings(date_from, date_to):
            month = booking.invoice_id.invoice_date.replace(day=1)
            entry = months.setdefault(month, {"sales": 0.0, "purchases": 0.0})
            entry["sales"] += revenue
            entry["purchases"] += self._forecast_charges(booking, revenue)
        return months

    def _forecast(self, date_from, date_to, realised_sales, realised_purchases):
        sales = purchases = nights = 0.0
        for booking, revenue in self._forecast_bookings(date_from, date_to):
            sales += revenue
            purchases += self._forecast_charges(booking, revenue)
            nights += booking.nights
        return {
            "sales": sales,
            "purchases": purchases,
            "margin": sales - purchases,
            "nights": nights,
            "adr": sales / nights if nights else None,
            "landing_sales": realised_sales + sales,
            "landing_purchases": realised_purchases + purchases,
            "landing_margin": realised_sales + sales - realised_purchases - purchases,
        }

    # Average price of a night

    def _adr(self, date_from, date_to):
        """Average price of a night, excluding the tourist tax, by channel.

        Confirmed stays departing in the period, owner stays and stays
        without amount left out.
        """
        owners = self.env.ref(
            "pn_channel_ical.channel_owners", raise_if_not_found=False
        )
        domain = [
            ("state", "=", "confirmed"),
            ("date_to", ">=", date_from),
            ("date_to", "<=", date_to),
            ("amount_gross", ">", 0),
        ]
        if owners:
            domain.append(("channel_id", "!=", owners.id))
        channels = {}
        for booking in self.env["pn.booking"].sudo().search(domain):
            channel = booking.channel_id
            entry = channels.setdefault(
                channel.id,
                {
                    "channel": channel.name,
                    "to_check": not channel.commission_rate and not channel.is_manual,
                    "nights": 0,
                    "revenue": 0.0,
                    "known_nights": 0,
                    "charges": 0.0,
                    "net": 0.0,
                },
            )
            entry["nights"] += booking.nights
            entry["revenue"] += booking.amount_gross
            if booking.amount_net:
                entry["known_nights"] += booking.nights
                entry["charges"] += booking.commission + booking.transaction_fee
                entry["net"] += booking.amount_net
        rows = []
        for entry in channels.values():
            nights = entry["nights"]
            known = entry["known_nights"]
            rows.append(
                {
                    "channel": entry["channel"],
                    "to_check": entry["to_check"],
                    "nights": nights,
                    "revenue": entry["revenue"],
                    "adr": entry["revenue"] / nights,
                    "charges_per_night": entry["charges"] / known if known else None,
                    "net_per_night": entry["net"] / known if known else None,
                }
            )
        rows.sort(key=lambda row: -row["nights"])
        nights = sum(row["nights"] for row in rows)
        revenue = sum(row["revenue"] for row in rows)
        return {
            "value": revenue / nights if nights else None,
            "nights": nights,
            "channels": rows,
        }

    def _adr_kpis(self, date_from, date_to):
        adr = self._adr(date_from, date_to)
        before = self._adr(previous_year(date_from), previous_year(date_to))
        kpis = {
            "adr": adr["value"],
            "adr_nights": adr["nights"],
            "adr_previous": before["value"],
            "adr_growth": growth(adr["value"] or 0.0, before["value"] or 0.0),
        }
        return kpis, adr["channels"]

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
            (
                "full_year",
                self.env._("Full year"),
                date(today.year, 1, 1),
                date(today.year, 12, 31),
            ),
            (
                "next_6_months",
                self.env._("Next 6 months"),
                today + relativedelta(days=1),
                today + relativedelta(months=6),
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
    def get_dashboard_data(self, date_from, date_to, history=None):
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
        forecast = self._forecast(date_from, date_to, sales, purchases)
        adr_kpis, adr_channels = self._adr_kpis(date_from, date_to)
        years = self._history_years(history)
        return {
            "currency": self.env.company.currency_id.name,
            "date_from": fields.Date.to_string(date_from),
            "date_to": fields.Date.to_string(date_to),
            "threshold": self._threshold(),
            "history_years": years,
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
                "rate_change_month": self._rate_change(month_now, month_before),
                "receivable": self._open_amount(SALE_TYPES),
                "payable": self._open_amount(PURCHASE_TYPES),
                "overdue_customers": self._open_amount(SALE_TYPES, today),
                "overdue_suppliers": self._open_amount(PURCHASE_TYPES, today),
                "cash": self._cash(date_from, date_to),
                "forecast": forecast,
                "adr_forecast": forecast["adr"],
                **adr_kpis,
            },
            "adr_channels": adr_channels,
            "monthly": self._monthly(date_from, date_to),
            "history": self._history(date_from, date_to, years),
            "top_customers": self._top("sale", date_from, date_to, sales),
            "top_suppliers": self._top("purchase", date_from, date_to, purchases),
            "domains": {
                "sales": self._move_domain(SALE_TYPES, date_from, date_to),
                "purchases": self._move_domain(PURCHASE_TYPES, date_from, date_to),
                "forecast": self._forecast_domain(date_from, date_to),
                "receivable": self._open_domain(SALE_TYPES),
                "payable": self._open_domain(PURCHASE_TYPES),
                "overdue": self._open_domain(SALE_TYPES + PURCHASE_TYPES, today),
            },
        }
