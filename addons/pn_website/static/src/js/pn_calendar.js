/* Availability calendar of the booking page, also used to pick the stay dates. */
(function () {
    "use strict";
    var box = document.getElementById("pn_calendar_grid");
    var prev = document.getElementById("pn_cal_prev");
    var next = document.getElementById("pn_cal_next");
    if (!box || !prev || !next) {
        return;
    }
    var SHOWN = 2;
    var AHEAD = 12;
    var start = 0;
    var lang = document.documentElement.lang || "fr-FR";
    var busy = {};
    var inputFrom = document.getElementById("pn_date_from");
    var inputTo = document.getElementById("pn_date_to");
    var picked = {from: "", to: ""};

    function pad(n) {
        return String(n).padStart(2, "0");
    }
    function key(d) {
        return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
    }
    function parse(s) {
        var p = s.split("-");
        return new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
    }
    function mark(range) {
        // A stay occupies its nights: the departure day stays free.
        var day = parse(range.from);
        var guard = 0;
        while (key(day) !== range.to && guard < 800) {
            busy[key(day)] = true;
            day.setDate(day.getDate() + 1);
            guard += 1;
        }
    }
    function element(tag, className, text) {
        var node = document.createElement(tag);
        if (className) {
            node.className = className;
        }
        if (text !== undefined) {
            node.textContent = text;
        }
        return node;
    }
    function crosses(from, to) {
        // True when a booked night lies between arrival and departure.
        var day = parse(from);
        while (key(day) !== to) {
            if (busy[key(day)]) {
                return true;
            }
            day.setDate(day.getDate() + 1);
        }
        return false;
    }
    function pick(id) {
        if (!inputFrom || !inputTo) {
            return;
        }
        if (!picked.from || picked.to || id <= picked.from) {
            if (busy[id]) {
                return;
            }
            picked = {from: id, to: ""};
        } else if (crosses(picked.from, id)) {
            picked = busy[id] ? {from: "", to: ""} : {from: id, to: ""};
        } else {
            picked.to = id;
        }
        inputFrom.value = picked.from;
        inputTo.value = picked.to;
        inputFrom.dispatchEvent(new Event("change", {bubbles: true}));
        inputTo.dispatchEvent(new Event("change", {bubbles: true}));
        render();
    }
    function sync() {
        picked = {from: inputFrom.value, to: inputTo.value};
        render();
    }
    function render() {
        var now = new Date();
        var today = key(now);
        var busyLabel = (document.querySelector(".pn-key-busy") || {}).textContent || "";
        box.textContent = "";
        for (var m = start; m !== start + SHOWN; m += 1) {
            var first = new Date(now.getFullYear(), now.getMonth() + m, 1);
            var month = element("div", "pn-cal-month");
            month.appendChild(
                element("h3", "h6", first.toLocaleDateString(lang, {month: "long", year: "numeric"}))
            );
            var grid = element("div", "pn-cal-grid");
            for (var w = 0; w !== 7; w += 1) {
                // 2024-01-01 is a Monday: weeks start on Monday.
                grid.appendChild(
                    element("span", "pn-cal-head", new Date(2024, 0, 1 + w).toLocaleDateString(lang, {weekday: "narrow"}))
                );
            }
            var offset = (first.getDay() + 6) % 7;
            for (var b = 0; b !== offset; b += 1) {
                grid.appendChild(element("span", "pn-cal-day pn-cal-blank"));
            }
            var count = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
            for (var n = 1; n !== count + 1; n += 1) {
                var date = new Date(first.getFullYear(), first.getMonth(), n);
                var id = key(date);
                var classes = "pn-cal-day";
                if (id < today) {
                    classes += " pn-cal-past";
                } else if (busy[id]) {
                    classes += " pn-cal-busy";
                }
                if (picked.from && id === picked.from) {
                    classes += " pn-cal-chosen pn-cal-start";
                } else if (picked.to && id === picked.to) {
                    classes += " pn-cal-chosen pn-cal-end";
                } else if (picked.to && id > picked.from && id < picked.to) {
                    classes += " pn-cal-chosen";
                }
                var cell = element("span", classes, String(n));
                if (id >= today && inputFrom && (!busy[id] || id === picked.from || (picked.from && !picked.to && id > picked.from && !crosses(picked.from, id)))) {
                    cell.classList.add("pn-cal-pick");
                    cell.setAttribute("role", "button");
                    cell.setAttribute("tabindex", "0");
                    cell.dataset.day = id;
                }
                if (busy[id] && id >= today) {
                    cell.setAttribute("aria-label", n + ": " + busyLabel);
                }
                grid.appendChild(cell);
            }
            month.appendChild(grid);
            box.appendChild(month);
        }
        prev.disabled = start === 0;
        next.disabled = start + SHOWN >= AHEAD;
    }
    function move(step) {
        start = Math.max(0, Math.min(AHEAD - SHOWN, start + step));
        render();
    }
    box.addEventListener("click", function (event) {
        var day = event.target.dataset && event.target.dataset.day;
        if (day) {
            pick(day);
        }
    });
    box.addEventListener("keydown", function (event) {
        var day = event.target.dataset && event.target.dataset.day;
        if (day && (event.key === "Enter" || event.key === " ")) {
            event.preventDefault();
            pick(day);
        }
    });
    if (inputFrom && inputTo) {
        inputFrom.addEventListener("change", sync);
        inputTo.addEventListener("change", sync);
    }
    prev.addEventListener("click", function () {
        move(-SHOWN);
    });
    next.addEventListener("click", function () {
        move(SHOWN);
    });

    fetch("/pn/calendar")
        .then(function (response) {
            return response.json();
        })
        .then(function (data) {
            data.busy.forEach(mark);
            render();
        })
        .catch(function () {
            box.textContent = "";
        });
})();
