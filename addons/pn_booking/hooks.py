def post_init_hook(env):
    """Create a booking to complete for each stay imported before the install."""
    events = env["pn.channel.event"].search([("state", "=", "active")])
    events._pn_booking_ensure()
