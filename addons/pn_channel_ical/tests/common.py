from odoo.tools import file_open


def read_fixture(name):
    """Return the bytes of a fictitious ICS file shipped with the tests."""
    with file_open(f"pn_channel_ical/tests/data/{name}", "rb") as handle:
        return handle.read()
