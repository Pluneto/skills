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
    plain = text.replace("€", "").replace(" ", "").replace("\u00a0", "")
    if plain.startswith("(") and plain.endswith(")"):
        plain = "-" + plain[1:-1]
    try:
        return f"{float(plain.replace(',', '')):.2f}"
    except ValueError:
        raise BadField(f"bad amount '{text}'") from None
