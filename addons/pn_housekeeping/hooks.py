OLD_PREFIX = "pn_cesu"
NEW_PREFIX = "pn_housekeeping"
PARAMETERS = ("employee_id", "partner_id")


def post_init_hook(env):
    """Take over the settings and cleaning links of the module this one replaces.

    Nothing happens on a fresh database. The old module is uninstalled
    afterwards, which removes its own fields and data.
    """
    params = env["ir.config_parameter"].sudo()
    for name in PARAMETERS:
        value = params.get_param(f"{OLD_PREFIX}.{name}")
        if value and not params.get_param(f"{NEW_PREFIX}.{name}"):
            params.set_param(f"{NEW_PREFIX}.{name}", value)
    env.cr.execute(
        """
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'pn_booking' AND column_name = 'attendance_id'
        """
    )
    if env.cr.fetchone():
        env.cr.execute(
            """
            UPDATE pn_booking
            SET housekeeping_attendance_id = attendance_id
            WHERE attendance_id IS NOT NULL
              AND housekeeping_attendance_id IS NULL
            """
        )
