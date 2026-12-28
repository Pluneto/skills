import argparse
import re
import sys

from . import schedule, times
from .book import Book, UnknownReminder


def time_of_day(text):
    return bool(re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", text))


def planned(text):
    return text if time_of_day(text) else times.once_from_text(text)


def positive(text):
    if int(text) < 1:
        raise ValueError
    return int(text)


def parser():
    ap = argparse.ArgumentParser(prog="doses")
    ap.add_argument("--data", default=".")
    ap.add_argument("--now", type=times.from_text)
    commands = ap.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add")
    add.add_argument("person")
    add.add_argument("text")
    add.add_argument("--at", required=True, type=planned)
    add.add_argument("--every", type=schedule.checked_every)
    zone = commands.add_parser("zone")
    zone.add_argument("person")
    zone.add_argument("zone", type=schedule.checked_zone)
    for name in ("pause", "resume"):
        commands.add_parser(name).add_argument("id", type=int)
    coming = commands.add_parser("next")
    coming.add_argument("id", type=int)
    coming.add_argument("--count", type=positive, default=1)
    commands.add_parser("list")
    commands.add_parser("remove").add_argument("id", type=int)
    commands.add_parser("tick")
    return ap


def main():
    ap = parser()
    args = ap.parse_args()
    if args.action == "add" and isinstance(args.at, str) != bool(args.every):
        ap.error("--at HH:MM goes together with --every")
    book = Book(args.data)
    now = args.now or times.now()
    try:
        if args.action == "add" and args.every:
            print(book.add_repeating(args.person, args.text, args.at, args.every, now))
        elif args.action == "add":
            print(book.add(args.person, args.text, args.at))
        elif args.action == "list":
            for row in book.rows():
                print(*row, sep="\t")
        elif args.action == "remove":
            book.remove(args.id)
        elif args.action == "zone":
            book.set_zone(args.person, args.zone, now)
        elif args.action == "pause":
            book.pause(args.id)
        elif args.action == "resume":
            book.resume(args.id, now)
        elif args.action == "next":
            for moment in book.coming(args.id, args.count, now):
                print(moment.isoformat(timespec="minutes"))
        elif args.action == "tick":
            book.tick(now)
    except UnknownReminder as unknown:
        print(f"doses: no reminder {unknown}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
