import argparse
import sys
from datetime import date

from . import animals, reports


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
    sub.add_parser("animal").add_argument("number")
    return ap


def answer(args):
    if args.cmd == "year":
        return reports.year(args.data, args.year)
    if args.cmd == "years":
        return reports.all_years(args.data)
    if args.cmd == "kinds":
        return reports.kinds(args.data, args.year)
    if args.cmd == "purposes":
        return reports.purposes(args.data, args.year)
    if args.cmd == "long":
        return animals.long(args.data, args.nights)
    if args.cmd == "house":
        return animals.house(args.data, args.day)
    return [animals.card(args.data, args.number)]


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        for line in answer(args):
            print(line)
    except (animals.Unknown, OSError) as problem:
        print(problem, file=sys.stderr)
        return 2
    return 0
