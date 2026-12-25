from datetime import datetime, time, timedelta

from odoo import SUPERUSER_ID, api, fields

NEW_TEMPLATES = [
    "mail_template_booked",
    "mail_template_booked_late",
    "mail_template_prepare",
    "mail_template_keys",
    "mail_template_thanks",
]
OLD_TEMPLATES = [
    "mail_template_confirmation",
    "mail_template_balance",
    "mail_template_arrival",
]
SEND_HOUR_UTC = 16  # 17:00 in Paris in winter: the keys mail says "Bonsoir"


def migrate(cr, version):
    """New guest e-mails: keep the sender, drop the old templates, evening cron."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    old = env.ref("pn_booking.mail_template_confirmation", raise_if_not_found=False)
    if old:
        values = {"email_from": old.email_from, "reply_to": old.reply_to}
        for name in NEW_TEMPLATES:
            template = env.ref(f"pn_booking.{name}", raise_if_not_found=False)
            if template:
                template.write(values)
    for name in OLD_TEMPLATES:
        template = env.ref(f"pn_booking.{name}", raise_if_not_found=False)
        if template:
            template.unlink()
    cron = env.ref("pn_booking.cron_booking_reminders", raise_if_not_found=False)
    if cron:
        now = fields.Datetime.now()
        next_call = datetime.combine(now.date(), time(SEND_HOUR_UTC))
        if next_call <= now:
            next_call += timedelta(days=1)
        cron.write(
            {
                "cron_name": "Bookings: send the e-mails to the guests",
                "code": "model._cron_send_guest_mails()",
                "nextcall": next_call,
            }
        )
