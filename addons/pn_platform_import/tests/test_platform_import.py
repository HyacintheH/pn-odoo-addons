import base64
from datetime import date

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..wizard import airbnb_csv

PAYOUT = {"Type": "Payout", "Date": "05/13/2098"}


def _row(code="HMTEST0001", start="05/10/2098", end="05/12/2098", **values):
    return {
        "Date": "05/11/2098",
        "Type": "Réservation",
        "Code de confirmation": code,
        "Date de début": start,
        "Date de fin": end,
        "Adultes": "2",
        "Enfants": "1",
        "Montant": "185.00",
        "Frais de service": "15,00",
        "Frais de Versement sur carte bancaire": "",
        "Revenus bruts": "200.00",
        "Taxes reversées par Airbnb": "4,40",
        **values,
    }


def _csv(*rows, columns=airbnb_csv.COLUMNS):
    lines = [",".join(columns)]
    for row in rows:
        lines.append(",".join(f'"{row.get(column, "")}"' for column in columns))
    return "\n".join(lines).encode("utf-8-sig")


@tagged("post_install", "-at_install")
class TestPlatformImport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.airbnb = cls.env.ref("pn_channel_ical.channel_airbnb")
        cls.platform = cls.env["res.partner"].create({"name": "Test Platform"})
        cls.airbnb.write(
            {"partner_id": cls.platform.id, "tourist_tax_by_platform": True}
        )

    def _preview(self, *rows):
        wizard = self.env["pn.platform.import"].create(
            {"data_file": base64.b64encode(_csv(*rows))}
        )
        wizard.action_preview()
        return wizard

    def _booking(self, **values):
        return self.env["pn.booking"].create(
            {
                "channel_id": self.airbnb.id,
                "date_from": date(2098, 5, 10),
                "date_to": date(2098, 5, 12),
                "state": "to_complete",
                **values,
            }
        )

    def _bills(self):
        return self.env["account.move"].search(
            [("move_type", "=", "in_invoice"), ("partner_id", "=", self.platform.id)]
        )

    def test_preview_writes_nothing_and_drops_the_file(self):
        booking = self._booking()
        wizard = self._preview(PAYOUT, _row(), {"Type": "Ajustement"})
        self.assertFalse(wizard.data_file)
        self.assertEqual(wizard.line_ids.booking_id, booking)
        self.assertEqual(wizard.line_ids.status, "to_complete")
        self.assertEqual(wizard.unknown_rows, "4: Ajustement")
        self.assertFalse(booking.platform_ref)
        self.assertFalse(self._bills())

    def test_apply_completes_the_booking_and_bills_the_fee(self):
        booking = self._booking()
        self._preview(_row()).action_apply()
        self.assertEqual(booking.platform_ref, "HMTEST0001")
        self.assertEqual(booking.state, "confirmed")
        self.assertEqual((booking.adults, booking.children), (2, 1))
        self.assertEqual(booking.amount_gross, 200)
        self.assertEqual(booking.commission, 15)
        self.assertEqual(booking.amount_net, 185)
        self.assertEqual(booking.tourist_tax, 4.4)
        self.assertEqual(booking.payment_date, date(2098, 5, 11))
        bill = self._bills()
        self.assertEqual(bill.state, "draft")
        self.assertEqual(bill.amount_total, 15)
        self.assertEqual(booking.commission_bill_id, bill)

    def test_importing_twice_creates_no_duplicate(self):
        self._booking()
        self._preview(_row()).action_apply()
        wizard = self._preview(_row())
        self.assertEqual(wizard.line_ids.status, "imported")
        self.assertFalse(wizard.line_ids.apply)
        wizard.line_ids.apply = True
        wizard.action_apply()
        self.assertEqual(len(self._bills()), 1)
        self.assertEqual(self._bills().amount_total, 15)

    def test_same_month_joins_the_draft_bill(self):
        self._booking()
        self._preview(_row()).action_apply()
        other = self._booking(date_from=date(2098, 5, 20), date_to=date(2098, 5, 22))
        self._preview(
            _row("HMTEST0002", "05/20/2098", "05/22/2098")
        ).action_apply()
        self.assertEqual(self._bills().amount_total, 30)
        self.assertEqual(other.commission_bill_id, self._bills())

    def test_bill_entered_by_hand_is_not_doubled(self):
        self.env["account.move"].create(
            {
                "move_type": "in_invoice",
                "partner_id": self.platform.id,
                "invoice_date": date(2098, 5, 31),
            }
        )
        booking = self._booking()
        wizard = self._preview(_row())
        wizard.action_apply()
        self.assertEqual(len(self._bills()), 1)
        self.assertFalse(booking.commission_bill_id)
        self.assertIn("2098-05", wizard.result)

    def test_missing_stay_is_created_only_when_ticked(self):
        wizard = self._preview(_row())
        self.assertEqual(wizard.line_ids.status, "missing")
        with self.assertRaises(UserError):
            wizard.action_apply()
        wizard.line_ids.apply = True
        wizard.action_apply()
        booking = self.env["pn.booking"].search([("platform_ref", "=", "HMTEST0001")])
        self.assertEqual(booking.channel_id, self.airbnb)
        self.assertEqual(booking.state, "confirmed")

    def test_difference_is_shown_and_not_ticked(self):
        booking = self._booking(amount_gross=250)
        wizard = self._preview(_row())
        self.assertEqual(wizard.line_ids.status, "difference")
        self.assertFalse(wizard.line_ids.apply)
        self.assertEqual(wizard.line_ids.booking_gross, 250)
        self.assertEqual(booking.amount_gross, 250)

    def test_other_file_is_refused(self):
        wizard = self.env["pn.platform.import"].create(
            {"data_file": base64.b64encode(_csv(_row(), columns=("Date", "Type")))}
        )
        with self.assertRaises(UserError):
            wizard.action_preview()
