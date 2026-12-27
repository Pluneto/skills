import csv
import io
from collections import namedtuple
from pathlib import Path

from .fields import BadField, read_amount, read_date

Row = namedtuple("Row", "date name email amount reference")


class BadFile(Exception):
    pass


def read(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    heading = text.split("\n", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter=";" if heading.count(";") > heading.count(",") else ",")
    columns = [name.strip().lower() for name in next(reader, [])]
    if not {"date", "name", "amount"} <= set(columns):
        raise BadFile(f"{path} has no columns Date, Name and Amount")
    rows, problems = [], []
    for values in reader:
        if not any(value.strip() for value in values):
            continue
        cells = {**dict.fromkeys(("email", "reference"), ""), **dict(zip(columns, values))}
        try:
            rows.append(Row(read_date(cells.get("date", "")), cells.get("name", "").strip(), cells["email"].strip(),
                            read_amount(cells.get("amount", "")), cells["reference"].strip()))
        except BadField as problem:
            problems.append(f"line {reader.line_num}: {problem}")
    return rows, problems
