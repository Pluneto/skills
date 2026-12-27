from decimal import Decimal, InvalidOperation

from .errors import Refused

STEP = 10
SHORTEST = 30


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise Refused("bad_request", f"{value!r} is not a number")
    try:
        found = Decimal(str(value))
    except InvalidOperation:
        found = Decimal("NaN")
    if not found.is_finite() or abs(found) > 10 ** 9:
        raise Refused("bad_request", f"{value!r} is not a number")
    return found


def centimetres(metres):
    cm = number(metres) * 100
    if cm < 0 or cm % STEP:
        raise Refused("bad_length", f"{metres} m is not in steps of {STEP} cm")
    return int(cm)


def piece_length(metres):
    cm = centimetres(metres)
    if cm < SHORTEST:
        raise Refused("bad_length", f"the shortest piece is {SHORTEST} cm")
    return cm


def cents(amount):
    found = number(amount) * 100
    if found <= 0 or found % 1:
        raise Refused("bad_request", f"{amount} is not a price")
    return int(found)


def piece_price(cents_for_a_metre, cm):
    return (cents_for_a_metre * cm + 50) // 100


def show(hundredths):
    return f"{hundredths / 100:.2f}"
