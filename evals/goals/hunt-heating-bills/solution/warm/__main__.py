import argparse
import sys

from warm.check import problems
from warm.heat import by_month, whole
from warm.house import WarmError, load
from warm.issue import correct, issue
from warm.split import bills, by_flat


def show(bill):
    return f"{bill.flat}  {bill.name}  {bill.days} days  {bill.kwh} kWh  {bill.total}"


def do_bills(house, args):
    if args.year:
        return [show(bill) for bill in bills(house, args.year)]
    lines = []
    for year in house.years:
        lines += [f"== {year.name} ==", *(show(bill) for bill in bills(house, year.name))]
    return lines


def do_issue(house, args):
    issue(house, args.year)
    return [f"issued {args.year}"]


def do_correct(house, args):
    return correct(house, args.year)


def do_compare(house, args):
    before, after = by_flat(house, args.before), by_flat(house, args.after)
    return [f"{flat}  {before[flat]}  {after[flat]}" for flat in before]


def do_use(house, args):
    year = house.year(args.year)
    return [f"{flat.id}  {month}  {whole(heat)} kWh" for flat in house.flats for month, heat in by_month(flat, year)]


def main():
    ap = argparse.ArgumentParser(prog="warm")
    commands = ap.add_subparsers(required=True)
    for name, do, words in (("bills", do_bills, "print the bills"), ("issue", do_issue, "keep the bills as they are sent out"),
                            ("correct", do_correct, "correct the bills that were sent out"),
                            ("compare", do_compare, "compare two years"), ("use", do_use, "print the heat of each month"),
                            ("check", None, "look for what can't be right")):
        command = commands.add_parser(name, help=words)
        command.add_argument("house")
        if name in ("bills", "issue", "correct", "use"):
            command.add_argument("--year", required=name != "bills")
        if name == "compare":
            command.add_argument("before")
            command.add_argument("after")
        command.set_defaults(do=do)
    args = ap.parse_args()
    try:
        house = load(args.house)
        found = list(problems(house))
        if args.do is None:
            print("".join(f"{line}\n" for line in found), end="")
            return 1 if found else 0
        if found:
            raise WarmError(*found)
        print("".join(f"{line}\n" for line in args.do(house, args)), end="")
    except WarmError as error:
        print("\n".join(error.problems), file=sys.stderr)
        return 1
    return 0


sys.exit(main())
