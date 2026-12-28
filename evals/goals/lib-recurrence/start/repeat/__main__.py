import argparse
import calendar
from datetime import date
from pathlib import Path

from repeat import RuleError, parse


def month(text):
    try:
        first = date.fromisoformat(text + "-01")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} is not a month such as 2026-03") from None
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


ap = argparse.ArgumentParser(prog="repeat")
ap.add_argument("file")
ap.add_argument("month", type=month)
args = ap.parse_args()
found = []
for number, line in enumerate(Path(args.file).read_text(encoding="utf-8").splitlines(), 1):
    if line.strip():
        name, _, text = line.partition("|")
        try:
            found += [(day, name.strip()) for day in parse(text).between(*args.month)]
        except RuleError as error:
            ap.exit(1, f"{args.file}:{number}: {error}\n")
for day, name in sorted(found):
    print(f"{day:%a} {day} {name}")
