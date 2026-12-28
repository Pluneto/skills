from .errors import Refused

STEP = 10
SHORTEST = 30


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise Refused("bad_request", f"{value!r} is not a number")
    try:
        return float(value)
    except ValueError:
        raise Refused("bad_request", f"{value!r} is not a number") from None


def centimetres(metres):
    cm = int(number(metres) * 100)
    if cm < 0 or cm % STEP:
        raise Refused("bad_length", f"{metres} m is not in steps of {STEP} cm")
    return cm


def piece_length(metres):
    cm = centimetres(metres)
    if cm < SHORTEST:
        raise Refused("bad_length", f"the shortest piece is {SHORTEST} cm")
    return cm


def cents(amount):
    found = int(number(amount) * 100)
    if found <= 0:
        raise Refused("bad_request", f"{amount} is not a price")
    return found


def show(hundredths):
    return f"{hundredths / 100:.2f}"
