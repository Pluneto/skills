import argparse
import sys
from datetime import date

from . import animals, city, reports
from .files import read


def parser():
    ap = argparse.ArgumentParser(prog="shelter")
    ap.add_argument("data")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("year").add_argument("year", type=int)
    sub.add_parser("years")
    sub.add_parser("kinds").add_argument("year", type=int)
    sub.add_parser("purposes").add_argument("year", type=int)
    sub.add_parser("long").add_argument("nights", type=int)
    sub.add_parser("house").add_argument("day", nargs="?", type=date.fromisoformat)
    sub.add_parser("city").add_argument("first", type=date.fromisoformat)
    sub.choices["city"].add_argument("last", type=date.fromisoformat)
    sub.choices["city"].add_argument("--animals", action="store_true")
    sub.add_parser("animal").add_argument("number")
    return ap


def answer(records, args):
    if args.cmd == "year":
        return reports.year(records, args.year)
    if args.cmd == "years":
        return reports.all_years(records)
    if args.cmd == "kinds":
        return reports.kinds(records, args.year)
    if args.cmd == "purposes":
        return reports.purposes(records, args.year)
    if args.cmd == "long":
        return animals.long(records, args.nights)
    if args.cmd == "city":
        return (city.animals if args.animals else city.report)(records, (args.first, args.last))
    if args.cmd == "house":
        return animals.house(records, args.day)
    return [animals.card(records, args.number)]


def main(argv=None):
    args = parser().parse_args(argv)
    if args.cmd == "city" and args.last < args.first:
        print(f"{args.last} is before {args.first}", file=sys.stderr)
        return 3
    try:
        records = read(args.data)
        for line in answer(records, args):
            print(line)
    except (animals.Unknown, OSError) as problem:
        print(problem, file=sys.stderr)
        return 2
    for problem in records.problems:
        print(problem, file=sys.stderr)
    return 1 if records.problems else 0
