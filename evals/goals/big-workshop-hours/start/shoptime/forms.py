import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .errors import ShopError


def parse_day(text):
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", text):
            return date.fromisoformat(text)
    except ValueError:
        pass
    raise ShopError(f"not a day: {text}")


def parse_month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise ShopError(f"not a month: {text}")
    return text


def parse_time(text):
    found = re.fullmatch(r"(\d+):([0-5]\d)", text)
    if not found:
        raise ShopError(f"not a time: {text}")
    return int(found[1]) * 60 + int(found[2])


def show_time(minutes):
    return f"{minutes // 60}:{minutes % 60:02d}"


def parse_money(text):
    if not re.fullmatch(r"\d+(\.\d{1,2})?", text):
        raise ShopError(f"not an amount: {text}")
    return int(Decimal(text) * 100)


def show_money(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def round_half_up(value):
    return int(Decimal(value).quantize(Decimal(1), ROUND_HALF_UP))


def columns(*parts):
    return "  ".join(str(part) for part in parts if part not in (None, ""))


def by_name(text):
    return text.casefold(), text
