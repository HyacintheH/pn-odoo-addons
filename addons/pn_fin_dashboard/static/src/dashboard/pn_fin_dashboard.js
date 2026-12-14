import { Component, onWillStart, onWillUnmount, useEffect, useRef, useState } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class PnFinDashboard extends Component {
    static template = "pn_fin_dashboard.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.monthlyRef = useRef("monthlyChart");
        this.yoyRef = useRef("yoyChart");
        this.charts = [];
        this.state = useState({
            presets: [],
            preset: "ytd",
            date_from: "",
            date_to: "",
            mode: "margin",
            data: null,
        });
        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            this.state.presets = await this.orm.call("pn.fin.dashboard", "period_presets", []);
            this.applyPreset("ytd");
            await this.load();
        });
        useEffect(
            () => this.renderCharts(),
            () => [this.state.data, this.state.mode]
        );
        onWillUnmount(() => this.destroyCharts());
    }

    applyPreset(key) {
        const preset = this.state.presets.find((p) => p.key === key);
        if (preset) {
            this.state.preset = key;
            this.state.date_from = preset.date_from;
            this.state.date_to = preset.date_to;
        }
    }

    async selectPreset(key) {
        this.applyPreset(key);
        await this.load();
    }

    async onCustomDate() {
        this.state.preset = "custom";
        await this.load();
    }

    async load() {
        if (!this.state.date_from || !this.state.date_to) {
            return;
        }
        this.state.data = await this.orm.call("pn.fin.dashboard", "get_dashboard_data", [
            this.state.date_from,
            this.state.date_to,
        ]);
    }

    setMode(mode) {
        this.state.mode = mode;
    }

    money(value) {
        const currency = (this.state.data && this.state.data.currency) || "EUR";
        const lang = (document.documentElement.lang || "fr").replace("_", "-");
        return new Intl.NumberFormat(lang, { style: "currency", currency }).format(value || 0);
    }

    percent(value) {
        if (value === null || value === undefined) {
            return "-";
        }
        const sign = value > 0 ? "+" : "";
        return `${sign}${value.toFixed(1)} %`;
    }

    points(value) {
        if (value === null || value === undefined) {
            return "-";
        }
        return `${value > 0 ? "+" : ""}${value.toFixed(1)}`;
    }

    rate(value) {
        return value === null || value === undefined ? "-" : `${value.toFixed(1)} %`;
    }

    badgeClass(value) {
        if (value === null || value === undefined) {
            return "text-bg-secondary";
        }
        return value >= 0 ? "text-bg-success" : "text-bg-danger";
    }

    openMoves(name, key) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: _t(name),
            res_model: "account.move",
            views: [
                [false, "list"],
                [false, "form"],
            ],
            domain: this.state.data.domains[key],
        });
    }

    openPartner(partnerId) {
        if (!partnerId) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "res.partner",
            res_id: partnerId,
            views: [[false, "form"]],
        });
    }

    destroyCharts() {
        for (const chart of this.charts) {
            chart.destroy();
        }
        this.charts = [];
    }

    renderCharts() {
        const data = this.state.data;
        if (!data || !this.monthlyRef.el || !this.yoyRef.el || !window.Chart) {
            return;
        }
        this.destroyCharts();
        const labels = data.monthly.map((m) => m.month);
        const useRate = this.state.mode === "rate";
        this.charts.push(
            new window.Chart(this.monthlyRef.el, {
                data: {
                    labels,
                    datasets: [
                        {
                            type: "bar",
                            label: _t("Sales"),
                            data: data.monthly.map((m) => m.sales),
                            backgroundColor: "#2e7d6b",
                            yAxisID: "y",
                            stack: "sales",
                        },
                        {
                            type: "bar",
                            label: _t("Forecast sales"),
                            data: data.monthly.map((m) => m.forecast_sales),
                            backgroundColor: "rgba(46, 125, 107, 0.35)",
                            yAxisID: "y",
                            stack: "sales",
                        },
                        {
                            type: "bar",
                            label: _t("Purchases"),
                            data: data.monthly.map((m) => m.purchases),
                            backgroundColor: "#d98e3f",
                            yAxisID: "y",
                            stack: "purchases",
                        },
                        {
                            type: "bar",
                            label: _t("Forecast charges"),
                            data: data.monthly.map((m) => m.forecast_purchases),
                            backgroundColor: "rgba(217, 142, 63, 0.35)",
                            yAxisID: "y",
                            stack: "purchases",
                        },
                        {
                            type: "line",
                            label: useRate ? _t("Profitability (%)") : _t("Gross margin"),
                            data: data.monthly.map((m) => (useRate ? m.rate : m.margin)),
                            borderColor: "#1f3a5f",
                            backgroundColor: "#1f3a5f",
                            yAxisID: useRate ? "y1" : "y",
                            spanGaps: true,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: { position: "left", stacked: true },
                        y1: { position: "right", display: useRate, grid: { drawOnChartArea: false } },
                    },
                },
            })
        );
        const months = Array.from({ length: 12 }, (_, i) => String(i + 1).padStart(2, "0"));
        this.charts.push(
            new window.Chart(this.yoyRef.el, {
                type: "line",
                data: {
                    labels: months,
                    datasets: [
                        {
                            label: String(data.yoy.year),
                            data: data.yoy.current,
                            borderColor: "#2e7d6b",
                            backgroundColor: "#2e7d6b",
                        },
                        {
                            label: String(data.yoy.year - 1),
                            data: data.yoy.previous,
                            borderColor: "#9aa5b1",
                            backgroundColor: "#9aa5b1",
                            borderDash: [6, 4],
                        },
                    ],
                },
                options: { responsive: true, maintainAspectRatio: false },
            })
        );
    }
}

registry.category("actions").add("pn_fin_dashboard", PnFinDashboard);
