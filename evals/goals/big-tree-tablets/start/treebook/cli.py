import argparse
import sys
from pathlib import Path

from . import fields, files, tablet
from .book import Book, history
from .errors import BookError


def parser():
    ap = argparse.ArgumentParser(prog="treebook")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("species")
    add.add_argument("street")
    for name in ("height", "girth", "checked", "note"):
        add.add_argument("--" + name, default="")
    change = sub.add_parser("set")
    change.add_argument("number", type=int)
    change.add_argument("field", choices=[name for name in fields.FIELDS if name != "felled"])
    change.add_argument("value")
    fell = sub.add_parser("fell")
    fell.add_argument("number", type=int)
    fell.add_argument("--on")
    sub.add_parser("list").add_argument("--street")
    for name in ("show", "history"):
        sub.add_parser(name).add_argument("number", type=int)
    due = sub.add_parser("due")
    due.add_argument("--before", required=True)
    due.add_argument("--street")
    sub.add_parser("streets")
    pack = sub.add_parser("pack")
    pack.add_argument("folder", type=Path)
    pack.add_argument("--name", required=True)
    pack.add_argument("--street", action="append", required=True)
    return ap


def listing(book, street):
    for number, tree in sorted(book.trees.items()):
        if street is None or tree["street"].casefold() == street.casefold():
            parts = [str(number), tree["species"], tree["street"], fields.show("height", tree["height"])]
            if tree["felled"]:
                parts.append(f"felled {tree['felled']}")
            print("  ".join(part for part in parts if part))


def show(book, number):
    for name, value in book.get(number).items():
        if value not in (None, ""):
            print(f"{name}: {fields.show(name, value)}")


def due(book, before, street):
    waiting = [(tree["checked"] or "", number, tree) for number, tree in book.trees.items()
               if not tree["felled"] and (tree["checked"] or "") < before]
    for checked, number, tree in sorted(waiting, key=lambda item: item[:2]):
        if street is None or tree["street"].casefold() == street.casefold():
            print(f"{number}  {tree['species']}  {tree['street']}  {checked or 'never checked'}")


def streets(book):
    found = {}
    for tree in book.trees.values():
        if not tree["felled"]:
            found.setdefault(tree["street"].casefold(), []).append(tree)
    for trees in sorted(found.values(), key=lambda trees: trees[0]["street"].casefold()):
        heights = [tree["height"] for tree in trees if tree["height"] is not None]
        highest = f"  highest {fields.show('height', max(heights))}" if heights else ""
        print(f"{trees[0]['street']}  {len(trees)}{highest}")


def run(args):
    book = Book()
    if args.cmd == "add":
        values = {name: fields.parse(name, getattr(args, name)) for name in ("height", "girth", "checked", "note")}
        print(f"tree {book.add({'species': args.species, 'street': args.street, **values})}")
    elif args.cmd == "set":
        book.set(args.number, args.field, fields.parse(args.field, args.value))
    elif args.cmd == "fell":
        book.set(args.number, "felled", fields.parse_day(args.on) if args.on else files.today())
    elif args.cmd == "list":
        listing(book, args.street)
    elif args.cmd == "due":
        due(book, fields.parse_day(args.before), args.street)
    elif args.cmd == "streets":
        streets(book)
    elif args.cmd == "show":
        show(book, args.number)
    elif args.cmd == "history":
        for row in history(args.number):
            print("  ".join([row["day"], row["by"], row["field"], f"{row['old']} -> {row['new']}"]))
    else:
        print(f"{tablet.pack(book, args.folder, args.name, args.street)} trees packed")
    book.save()


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except BookError as error:
        print(f"treebook: {error}", file=sys.stderr)
        return 1
    return 0
