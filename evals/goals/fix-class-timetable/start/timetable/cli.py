import argparse
import sys
from datetime import date

from . import edit, store, views
from .clock import zone_of
from .ics import calendar


def day(text):
    return date.fromisoformat(text).isoformat()


def parser():
    ap = argparse.ArgumentParser(prog="timetable")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    for name in ("id", "title", "room"):
        add.add_argument(name)
    add.add_argument("date", type=day)
    add.add_argument("time")
    add.add_argument("minutes", type=int)
    add.add_argument("--repeat", choices=("daily", "weekly", "monthly"))
    add.add_argument("--until", type=day)
    add.add_argument("--count", type=int)
    for name in ("cancel", "restore"):
        one = sub.add_parser(name)
        one.add_argument("id")
        one.add_argument("date", type=day)
    move = sub.add_parser("move")
    move.add_argument("id")
    move.add_argument("date", type=day)
    move.add_argument("new_date", type=day)
    move.add_argument("time")
    sub.add_parser("agenda").add_argument("date", type=day)
    following = sub.add_parser("next")
    following.add_argument("id")
    following.add_argument("--after", type=day, required=True)
    for name in ("clashes", "hours", "export"):
        one = sub.add_parser(name)
        if name == "hours":
            one.add_argument("id")
        one.add_argument("first", type=day)
        one.add_argument("last", type=day)
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    data = store.load()
    zone = zone_of(data)
    try:
        if args.cmd == "add":
            edit.add(data, zone, args)
            answer = [f"added {args.id}"]
        elif args.cmd == "cancel":
            edit.cancel(data, args.id, args.date)
            answer = [f"cancelled {args.id} on {args.date}"]
        elif args.cmd == "restore":
            edit.restore(data, args.id, args.date)
            answer = [f"restored {args.id} on {args.date}"]
        elif args.cmd == "move":
            edit.move(data, zone, args.id, args.date, args.new_date, args.time)
            answer = [f"moved {args.id} to {args.new_date} {args.time}"]
        elif args.cmd == "agenda":
            answer = views.agenda(data, zone, args.date)
        elif args.cmd == "next":
            answer = [views.upcoming(data, zone, args.id, args.after)]
        elif args.cmd == "clashes":
            answer = views.clashes(data, zone, args.first, args.last)
        elif args.cmd == "hours":
            answer = [views.hours(data, zone, args.id, args.first, args.last)]
        else:
            sys.stdout.write(calendar(views.between(data, zone, args.first, args.last)))
            return 0
    except (store.NotFound, ValueError) as problem:
        print(problem, file=sys.stderr)
        return 2
    if args.cmd in ("add", "cancel", "restore", "move"):
        store.save(data)
    for line in answer:
        print(line)
    return 0
