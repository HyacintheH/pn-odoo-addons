"""Pure iCal helpers: no Odoo environment needed, so they are easy to test."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event

LOCAL_TZ = ZoneInfo("Europe/Paris")
PRODID = "-//Pause Normande//pn_channel_ical//FR"


def _to_local_date(value):
    """Return the local calendar date of a DATE or DATE-TIME value."""
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(LOCAL_TZ)
        return value.date()
    return value


def parse_ics(content, today):
    """Parse an iCal feed into a list of stays.

    Each stay is a dict ``uid, date_from, date_to, summary``; ``date_to`` is the
    departure day and is exclusive (the night of that day is free). Cancelled
    events and stays that ended before ``today`` are skipped. A feed that is not
    valid iCal raises ``ValueError``.
    """
    try:
        calendar = Calendar.from_ical(content)
    except Exception as exc:
        raise ValueError(f"Invalid iCal feed: {exc}") from exc
    if not isinstance(calendar, Calendar) or calendar.name != "VCALENDAR":
        raise ValueError("Invalid iCal feed: no VCALENDAR found")
    stays = {}
    for component in calendar.walk("VEVENT"):
        if str(component.get("STATUS", "")).upper() == "CANCELLED":
            continue
        uid = str(component.get("UID", "")).strip()
        if not uid or "DTSTART" not in component:
            continue
        date_from = _to_local_date(component.decoded("DTSTART"))
        if "DTEND" in component:
            date_to = _to_local_date(component.decoded("DTEND"))
        else:
            date_to = date_from
        if date_to <= date_from:
            date_to = date_from + timedelta(days=1)
        if date_to < today:
            continue
        stays[uid] = {
            "uid": uid,
            "date_from": date_from,
            "date_to": date_to,
            "summary": str(component.get("SUMMARY", "")).strip(),
        }
    return list(stays.values())


def build_ics(stays, now=None):
    """Build an iCal feed from ``(uid, date_from, date_to)`` tuples.

    Only dates are published, under a generic summary: no guest data leaves
    Odoo.
    """
    now = now or datetime.now(ZoneInfo("UTC"))
    calendar = Calendar()
    calendar.add("PRODID", PRODID)
    calendar.add("VERSION", "2.0")
    calendar.add("CALSCALE", "GREGORIAN")
    for uid, date_from, date_to in stays:
        event = Event()
        event.add("UID", uid)
        event.add("DTSTAMP", now)
        event.add("DTSTART", date_from)
        event.add("DTEND", date_to)
        event.add("SUMMARY", "Indisponible")
        event.add("TRANSP", "OPAQUE")
        calendar.add_component(event)
    return calendar.to_ical()
