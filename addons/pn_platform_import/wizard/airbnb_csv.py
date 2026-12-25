"""Reader of the Airbnb earnings export (French headers).

The guest names and phone numbers of the file are never read.
"""

import csv
import io
from datetime import datetime

STAY_TYPE = "Réservation"
IGNORED_TYPES = ("Payout",)

DATE = "Date"
TYPE = "Type"
CODE = "Code de confirmation"
START = "Date de début"
END = "Date de fin"
ADULTS = "Adultes"
CHILDREN = "Enfants"
AMOUNT = "Montant"
SERVICE_FEE = "Frais de service"
CARD_FEE = "Frais de Versement sur carte bancaire"
GROSS = "Revenus bruts"
TOURIST_TAX = "Taxes reversées par Airbnb"

COLUMNS = (
    DATE,
    TYPE,
    CODE,
    START,
    END,
    ADULTS,
    CHILDREN,
    AMOUNT,
    SERVICE_FEE,
    CARD_FEE,
    GROSS,
    TOURIST_TAX,
)


def _amount(value):
    # The export mixes decimal points and decimal commas.
    text = "".join((value or "").split()).replace(",", ".")
    return float(text) if text else 0.0


def _date(value):
    return datetime.strptime(value.strip(), "%m/%d/%Y").date()


def parse(content):
    """Return ``(stays, unknown)`` from the bytes of the export.

    ``unknown`` lists the rows that are neither a stay nor a payout, or that
    cannot be read. ``ValueError`` is raised when the file is not the export.
    """
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    missing = [column for column in COLUMNS if column not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(", ".join(missing))
    stays, unknown = [], []
    for number, row in enumerate(reader, start=2):
        kind = (row[TYPE] or "").strip()
        if kind in IGNORED_TYPES:
            continue
        label = f"{number}: {kind} {(row[CODE] or '').strip()}".strip()
        if kind != STAY_TYPE:
            unknown.append(label)
            continue
        try:
            stays.append(
                {
                    "platform_ref": row[CODE].strip(),
                    "date_from": _date(row[START]),
                    "date_to": _date(row[END]),
                    "payment_date": _date(row[DATE]),
                    "adults": int(row[ADULTS] or 0),
                    "children": int(row[CHILDREN] or 0),
                    "amount_gross": _amount(row[GROSS]),
                    "commission": _amount(row[SERVICE_FEE]),
                    "transaction_fee": _amount(row[CARD_FEE]),
                    "tourist_tax": _amount(row[TOURIST_TAX]),
                    "amount_net": _amount(row[AMOUNT]),
                }
            )
        except ValueError:
            unknown.append(label)
    return stays, unknown
