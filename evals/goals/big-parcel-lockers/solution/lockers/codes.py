import os
import random
import re
from pathlib import Path


def next_number():
    path = os.environ.get("LOCKERS_NUMBERS")
    if not path:
        return random.randrange(1_000_000)
    first, *rest = Path(path).read_text().split()
    Path(path).write_text("".join(f"{line}\n" for line in rest))
    return int(first)


def six_digits(code):
    return str(code).zfill(6)


def new_code(taken):
    while True:
        code = six_digits(next_number())
        if code not in taken:
            return code


def typed_code(sent):
    if isinstance(sent, int) and not isinstance(sent, bool) and sent >= 0:
        return six_digits(sent)
    return sent if isinstance(sent, str) and re.fullmatch("[0-9]{6}", sent) else None


def codes_of(parcel):
    return [six_digits(code) for code in (parcel["code"], *(parcel.get("old_codes") or []))]


def with_code(parcels, code):
    return [parcel for parcel in parcels if re.fullmatch("[0-9]+", code) and six_digits(code) in codes_of(parcel)]
