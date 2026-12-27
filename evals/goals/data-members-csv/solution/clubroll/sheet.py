import csv
import io
import re
import sys

from .members import COLUMNS, value
from .store import ClubError

FORMULA = re.compile(r"'*[=+@-]")


def protected(text):
    return "'" + text if FORMULA.match(text) else text


def unprotected(text):
    return text[1:] if text.startswith("'") and FORMULA.match(text) else text


def write(data, file):
    with open(file, "w", encoding="utf-8", newline="") as handle:
        out = csv.writer(handle)
        out.writerow(COLUMNS)
        for member in data["members"]:
            out.writerow([protected(str(value(member, column))) for column in COLUMNS])


def rows(text, delimiter):
    return csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)


def heading(reader):
    return [name.strip().lower() for name in next(reader, [])]


def read(file):
    try:
        with open(file, "rb") as handle:
            raw = handle.read()
    except OSError as error:
        raise ClubError(f"cannot read {file}: {error.strerror}")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ClubError(f"{file} is neither UTF-8 nor Windows-1252")
    delimiter = max(",;\t", key=lambda sign: len(set(heading(rows(text, sign))) & set(COLUMNS)))
    reader = rows(text, delimiter)
    header = heading(reader)
    known = [name for name in header if name in COLUMNS]
    if not known or len(set(known)) < len(known):
        raise ClubError(f"the first line of {file} must name each column once")
    for name in header:
        if name not in COLUMNS:
            print(f"clubroll: column {name} is ignored", file=sys.stderr)
    start = reader.line_num + 1
    for cells in reader:
        cells = [cell.strip() for cell in cells]
        if any(cells):
            yield start, dict(zip(header, cells)), len(cells) > len(header)
        start = reader.line_num + 1
