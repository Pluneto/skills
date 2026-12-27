import os
import re
from datetime import date

from .errors import AskError


def today():
    return os.environ.get("ASKBUY_TODAY") or date.today().isoformat()


def parse_amount(text):
    if not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,2})?", text):
        raise AskError(f"not an amount: {text}")
    whole, _, part = text.partition(".")
    cents = int(whole) * 100 + int(part.ljust(2, "0"))
    if not cents:
        raise AskError("an amount is more than 0")
    return cents


def show_amount(cents):
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def parse_day(text):
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", text):
            return date.fromisoformat(text).isoformat()
    except ValueError:
        pass
    raise AskError(f"not a day: {text}")


def parse_year(text):
    if not re.fullmatch(r"[0-9]{4}", text):
        raise AskError(f"not a year: {text}")
    return text
