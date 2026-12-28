import os
import random
from pathlib import Path


def next_number():
    path = os.environ.get("LOCKERS_NUMBERS")
    if not path:
        return random.randrange(1_000_000)
    first, *rest = Path(path).read_text().split()
    Path(path).write_text("".join(f"{line}\n" for line in rest))
    return int(first)


def new_code():
    return str(next_number())


def with_code(parcels, code):
    return [parcel for parcel in parcels if int(parcel["code"]) == int(code)]
