import argparse
import json
import re
import sys
from pathlib import Path

from rain import RainError, places, readers
from rain.store import Store


def month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise argparse.ArgumentTypeError(f"{text} is not a month such as 2026-03")
    return text


def year(text):
    if not re.fullmatch(r"\d{4}", text):
        raise argparse.ArgumentTypeError(f"{text} is not a year")
    return text


def do_read(store, args):
    problems = 0
    for path in args.files:
        try:
            found = readers.read(path)
        except RainError as error:
            print(f"{path}: {error}", file=sys.stderr)
            problems = 1
            continue
        for line, message in found.problems:
            print(f"{path}:{line}: {message}", file=sys.stderr)
            problems = 1
        store.add(found, Path(path).name)
        unread = f", {len(found.problems)} not readable" if found.problems else ""
        print(f"read {Path(path).name}: {len(found.days)} days{unread}")
    store.save()
    return problems


def do_days(store, args):
    for place, days in places.by_place(store.gauges).items():
        if args.place in (None, place):
            for day, amount in days.items():
                if day.startswith(args.month):
                    print(f"{place}  {day}  {amount:.1f} mm")
    return 0


def do_months(store, args):
    for place, name, amount, days in places.months(store.gauges, args.year):
        print(f"{place}  {name}  {amount:.1f} mm  {days} days")
    return 0


def do_peaks(store, args):
    for place, day, amount, hour in places.peaks(store.gauges, args.year):
        print(f"{place}  {day}  {amount:.1f} mm  {hour}".rstrip())
    return 0


def do_dry(store, args):
    found = list(places.dry_runs(store.gauges, args.year))
    if args.json:
        print(json.dumps({"year": int(args.year), "places": found}, ensure_ascii=False))
        return 0
    dry = [entry for entry in found if entry["days"]]
    for entry in dry:
        print(f"{entry['place']}  {entry['days']} {'day' if entry['days'] == 1 else 'days'}  {entry['from']} to {entry['to']}")
    if not dry:
        print(f"no dry days in {args.year}")
    return 0


def main():
    ap = argparse.ArgumentParser(prog="rain")
    commands = ap.add_subparsers(required=True)
    for name, do, words in (("read", do_read, "read files into the store"), ("days", do_days, "print the rain of each day"),
                            ("months", do_months, "print the rain of each month"), ("peaks", do_peaks, "print the hours with the most rain"),
                            ("dry", do_dry, "print the longest dry time of each place")):
        command = commands.add_parser(name, help=words)
        command.add_argument("store")
        if name == "read":
            command.add_argument("files", nargs="+")
        elif name == "days":
            command.add_argument("--month", type=month, required=True)
            command.add_argument("--place")
        else:
            command.add_argument("--year", type=year, required=True)
        if name == "dry":
            command.add_argument("--json", action="store_true", help="print it for a program")
        command.set_defaults(do=do)
    args = ap.parse_args()
    try:
        return args.do(Store(args.store), args)
    except (RainError, OSError) as error:
        print(f"rain: {error}", file=sys.stderr)
        return 1


sys.exit(main())
