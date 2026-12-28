import re
from datetime import date

from .errors import LedgerError


def parse_amount(text):
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", text):
        raise LedgerError(f"not an amount: {text}")
    sign = -1 if text.startswith("-") else 1
    whole, _, part = text.lstrip("-").partition(".")
    return sign * (int(whole) * 100 + int(part.ljust(2, "0") or 0))


def show_amount(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def parse_date(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise LedgerError(f"not a date: {text}")
