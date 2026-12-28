import re
from dataclasses import dataclass
from fractions import Fraction
from math import floor

UNITS = {"g": "g", "gr": "g", "gram": "g", "grams": "g", "kg": "kg", "ml": "ml", "l": "l", "litre": "l", "litres": "l",
         "tsp": "tsp", "teaspoon": "tsp", "teaspoons": "tsp", "tbsp": "tbsp", "tablespoon": "tbsp",
         "tablespoons": "tbsp", "cup": "cups", "cups": "cups", "clove": "cloves", "cloves": "cloves",
         "pinch": "pinches", "pinches": "pinches"}
SMALL = {"kg": "g", "l": "ml"}
LARGE = {"g": "kg", "ml": "l"}
HALVES = {"¼": Fraction(1, 4), "½": Fraction(1, 2), "¾": Fraction(3, 4), "⅓": Fraction(1, 3), "⅔": Fraction(2, 3)}
NUMBER = r"\d+[ ]+\d+/[1-9]\d*|\d+/[1-9]\d*|\d+\.\d+|\d*[¼½¾⅓⅔]|\d+"
AMOUNT = re.compile(rf"(=?)[ ]*({NUMBER})(?:[ ]*-[ ]*({NUMBER}))?(?![\d./-])[ ]*(?:({'|'.join(sorted(UNITS, key=len, reverse=True))})(?!\w))?",
                    re.IGNORECASE)


@dataclass(frozen=True)
class Amount:
    low: Fraction
    high: Fraction
    unit: str = ""
    fixed: bool = False

    @staticmethod
    def of(value, unit=""):
        return Amount(value, value, unit)


ONCE = Amount.of(Fraction(1))


def number(text):
    total = Fraction(0)
    for part in text.split():
        if part[-1] in HALVES:
            total += Fraction(part[:-1] or 0) + HALVES[part[-1]]
        else:
            total += Fraction(part)
    return total


def measure(text):
    match = AMOUNT.match(text)
    if not match or text[match.end():].startswith("%"):
        return None, 0
    fixed, low, high, unit = match.groups()
    unit = UNITS[unit.lower()] if unit else ""
    return Amount(number(low), number(high or low), unit, bool(fixed)), len(match[0].rstrip())


def read(text):
    amount, length = measure(text)
    return amount, text[length:].strip() if amount else text


def nearest(value, step):
    return max(step, floor(value / step + Fraction(1, 2)) * step)


def small(amount):
    if amount.unit in SMALL:
        return Amount(amount.low * 1000, amount.high * 1000, SMALL[amount.unit], amount.fixed)
    return amount


def show_number(value):
    whole, rest = divmod(value, 1)
    if not rest:
        return str(whole)
    return f"{whole} {rest}" if whole else str(rest)


def show(amount):
    amount = small(amount)
    unit, ends = amount.unit, (amount.low, amount.high)
    if unit in LARGE and nearest(amount.high, 1) >= 1000:
        unit = LARGE[unit]
        texts = [f"{float(nearest(value / 1000, Fraction(1, 100))):.2f}".rstrip("0").rstrip(".") for value in ends]
    elif unit in LARGE:
        texts = [str(nearest(value, 1)) for value in ends]
    else:
        texts = [show_number(nearest(value, Fraction(1, 4))) for value in ends]
    return " ".join(filter(None, ["-".join(dict.fromkeys(texts)), unit]))
