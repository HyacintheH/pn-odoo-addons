import re

from odoo import SUPERUSER_ID, api

BOOKING_NAME = re.compile(r"^(RES/\d{4}/\d+)")
PLATFORM_REF = re.compile(r"Booking\s+(\d{6,})")


def migrate(cr, version):
    """Link the existing invoices to their booking, from the invoice reference."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    bookings = {b.name: b for b in env["pn.booking"].search([])}
    moves = env["account.move"].search(
        [
            ("move_type", "=", "out_invoice"),
            ("state", "!=", "cancel"),
            ("ref", "like", "RES/%"),
        ],
        order="state desc, id",  # posted before draft
    )
    for move in moves:
        match = BOOKING_NAME.match(move.ref or "")
        booking = bookings.get(match.group(1)) if match else None
        if not booking or booking.invoice_id:
            continue
        vals = {"invoice_id": move.id}
        ref = PLATFORM_REF.search(move.ref)
        if ref and not booking.platform_ref:
            vals["platform_ref"] = ref.group(1)
        booking.with_context(tracking_disable=True).write(vals)
