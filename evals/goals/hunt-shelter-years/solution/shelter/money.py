import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
KUNA_FOR_A_EURO = Decimal("7.53450")
FIRST_EURO_DAY = date(2023, 1, 1)
FIRST_FORM = re.compile(r"-?(\d+|\d{1,3}(\.\d{3})+)(,\d{1,2})?")
FORM = re.compile(r"-?\d+(\.\d{1,2})?")


def read_amount(text, first_form):
    text = text.strip()
    if not (FIRST_FORM if first_form else FORM).fullmatch(text):
        raise ValueError(f"'{text}' is not an amount")
    return Decimal(text.replace(".", "").replace(",", ".") if first_form else text)


def euros(amount, day):
    if day < FIRST_EURO_DAY:
        amount /= KUNA_FOR_A_EURO
    return amount.quantize(CENT, ROUND_HALF_UP)


def show(amount):
    return f"{amount:.2f}"
