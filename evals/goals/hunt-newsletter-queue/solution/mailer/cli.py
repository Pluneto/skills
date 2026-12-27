import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from . import lists, queue, readers, report
from .database import connect
from .worker import work


def parser():
    ap = argparse.ArgumentParser(prog="mailer")
    ap.add_argument("db")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("subscribe").add_argument("email")
    sub.choices["subscribe"].add_argument("--name")
    sub.add_parser("unsubscribe").add_argument("email")
    sub.add_parser("bounce").add_argument("email")
    sub.add_parser("import").add_argument("file")
    sub.add_parser("reader").add_argument("email")
    letter = sub.add_parser("newsletter")
    letter.add_argument("subject")
    letter.add_argument("file")
    letter.add_argument("--at")
    sub.add_parser("work")
    sub.add_parser("status").add_argument("id", type=int)
    sub.add_parser("failures").add_argument("id", type=int)
    sub.add_parser("retry").add_argument("id", type=int)
    sub.add_parser("report").add_argument("id", type=int)
    sub.add_parser("day").add_argument("day")
    sub.add_parser("month").add_argument("month")
    return ap


def answer(db, args):
    if args.cmd == "subscribe":
        readers.subscribe(db, args.email, args.name)
        return [f"subscribed {args.email}"]
    if args.cmd == "unsubscribe":
        readers.unsubscribe(db, args.email)
        return [f"unsubscribed {args.email}"]
    if args.cmd == "bounce":
        readers.bounce(db, args.email)
        return []
    if args.cmd == "import":
        return ["imported {}, left out {}".format(*lists.import_file(db, args.file))]
    if args.cmd == "reader":
        return [lists.card(db, args.email)]
    if args.cmd == "newsletter":
        number, count = queue.newsletter(db, args.subject, Path(args.file).read_text(encoding="utf-8"), args.at)
        return [f"{number} queued for {count}"]
    if args.cmd == "work":
        return ["sent {}, waiting {}, failed {}".format(*work(db, args.db))]
    if args.cmd == "status":
        return [queue.status(db, args.id)]
    if args.cmd == "report":
        return [json.dumps(report.report(db, args.id))]
    if args.cmd == "failures":
        return queue.failures(db, args.id)
    if args.cmd == "month":
        return lists.month(db, args.month)
    return [queue.usage(db, date.fromisoformat(args.day).isoformat())]


def retry(db, number):
    try:
        queued, failed = queue.retry(db, number)
    except queue.Unknown as problem:
        print(problem, file=sys.stderr)
        return 3
    print(f"queued {queued} of {failed}")
    return 0 if queued else 1


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        db = connect(args.db)
        if args.cmd == "retry":
            return retry(db, args.id)
        for line in answer(db, args):
            print(line)
        db.close()
    except (queue.Unknown, readers.Unknown, ValueError, OSError, sqlite3.Error) as problem:
        print(problem, file=sys.stderr)
        return 2
    return 0
