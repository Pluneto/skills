import argparse
import sys

from . import times
from .book import Book, UnknownReminder


def parser():
    ap = argparse.ArgumentParser(prog="doses")
    ap.add_argument("--data", default=".")
    ap.add_argument("--now", type=times.from_text)
    commands = ap.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add")
    add.add_argument("person")
    add.add_argument("text")
    add.add_argument("--at", required=True, type=times.once_from_text)
    commands.add_parser("list")
    commands.add_parser("remove").add_argument("id", type=int)
    commands.add_parser("tick")
    return ap


def main():
    args = parser().parse_args()
    book = Book(args.data)
    now = args.now or times.now()
    try:
        if args.action == "add":
            print(book.add(args.person, args.text, args.at))
        elif args.action == "list":
            for row in book.rows():
                print(*row, sep="\t")
        elif args.action == "remove":
            book.remove(args.id)
        elif args.action == "tick":
            book.tick(now)
    except UnknownReminder as unknown:
        print(f"doses: no reminder {unknown}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
