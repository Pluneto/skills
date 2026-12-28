import re
from datetime import datetime

DATES = ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y")


class BadField(Exception):
    pass


def read_date(text):
    for form in DATES:
        try:
            return datetime.strptime(text.strip(), form).date().isoformat()
        except ValueError:
            continue
    raise BadField(f"bad date '{text}'")


def read_amount(text):
    plain = re.sub(r"[€\s]", "", text)
    if plain.startswith("(") and plain.endswith(")"):
        plain = "-" + plain[1:-1]
    parts = re.fullmatch(r"([+-]?)(\d[\d.,]*?|)(?:[.,](\d{1,2}))?", plain)
    digits = re.sub(r"[.,]", "", parts[2]) if parts else ""
    if not parts or not (digits or parts[3]):
        raise BadField(f"bad amount '{text}'")
    amount = f"{int(digits or 0)}.{(parts[3] or '').ljust(2, '0')}"
    return "-" + amount if parts[1] == "-" and amount != "0.00" else amount
