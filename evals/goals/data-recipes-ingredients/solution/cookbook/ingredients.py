import re
from fractions import Fraction

WRITTEN = {"cup": "cup cups c", "tbsp": "tbsp tablespoon tablespoons", "tsp": "tsp teaspoon teaspoons",
           "g": "g gram grams", "kg": "kg", "ml": "ml", "l": "l liter liters", "clove": "clove cloves",
           "can": "can cans", "pinch": "pinch pinches"}
UNITS = {word: unit for unit, words in WRITTEN.items() for word in words.split()}
SIGNS = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4"}
NUMBER = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+[.,]\d+|\d*[½⅓⅔¼¾]|\d+)"
LINE = re.compile(rf"\s*({NUMBER})(?:\s*[-–]\s*({NUMBER}))?(?![\d/])\s*(.*)", re.S)
UNIT = re.compile(r"([A-Za-z]+)(?![^\s.])\.?(?:\s+of(?=\s))?\s*(.*)", re.S)


def number(text):
    for sign, plain in SIGNS.items():
        text = text.replace(sign, " " + plain)
    return sum(Fraction(part.replace(",", ".")) for part in text.split())


def unit_of(word):
    return {"T": "tbsp", "t": "tsp"}.get(word) or UNITS.get(word.lower())


def parse(text):
    if not isinstance(text, str):
        raise ValueError(f"ingredient is not text: {text!r}")
    plain = {"text": text, "amount": None, "max": None, "unit": None, "name": text.strip()}
    found = LINE.fullmatch(text)
    if not found:
        return plain
    low, high, name = found.groups()
    try:
        low, high = number(low), number(high) if high else None
    except ZeroDivisionError:
        return plain
    unit = None
    split = UNIT.fullmatch(name)
    if split and unit_of(split.group(1)):
        unit, name = unit_of(split.group(1)), split.group(2)
    return {"text": text, "amount": str(low), "max": None if high is None else str(high), "unit": unit,
            "name": name.strip()}


def amount(value):
    whole, rest = divmod(Fraction(value), 1)
    return " ".join(str(part) for part in (whole, rest) if part) or "0"


def line(item, factor=1):
    if item["amount"] is None:
        return item["name"]
    amounts = [amount(Fraction(item[key]) * factor) for key in ("amount", "max") if item[key] is not None]
    return " ".join(part for part in ("-".join(amounts), item["unit"], item["name"]) if part)


def total(items):
    sums = {}
    for item in items:
        key = item["name"].casefold(), item["unit"], item["amount"] is None
        entry = sums.setdefault(key, {**item, "max": None, "amount": None if key[2] else 0})
        if not key[2]:
            entry["amount"] += Fraction(item["max"] or item["amount"])
    return list(sums.values())
