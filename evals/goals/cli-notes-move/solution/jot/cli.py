import argparse
import sys

from . import links, move, notes
from .notes import JotError


def parser():
    ap = argparse.ArgumentParser(prog="jot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("new", "links", "backlinks", "pin"):
        sub.add_parser(name).add_argument("note")
    for name in ("list", "check", "pins"):
        sub.add_parser(name)
    mv = sub.add_parser("mv")
    mv.add_argument("old")
    mv.add_argument("new")
    mv.add_argument("--dry-run", action="store_true")
    return ap


def show_links(note):
    path = notes.existing(note)
    files = notes.files()
    for link in links.find(notes.read(path)):
        print(f"{link.written} -> {links.resolve(files, path, link) or '?'}")


def backlinks(note):
    path = notes.existing(note)
    files = notes.files()
    for other in notes.notes():
        if any(links.resolve(files, other, link) == path for link in links.find(notes.read(other))):
            print(other)


def check():
    files = notes.files()
    broken = 0
    for path in notes.notes():
        for link in links.find(notes.read(path)):
            if links.resolve(files, path, link) is None:
                print(f"{path}: {link.written}")
                broken = 1
    return broken


def pin(note):
    path = notes.existing(note)
    pinned = notes.pins()
    if path not in pinned:
        notes.save_pins([*pinned, path])


def run(args):
    if args.cmd == "new":
        print(notes.new(args.note))
    elif args.cmd == "links":
        show_links(args.note)
    elif args.cmd == "backlinks":
        backlinks(args.note)
    elif args.cmd == "check":
        return check()
    elif args.cmd == "mv":
        for line in move.move(args.old, args.new, args.dry_run):
            print(line)
    elif args.cmd == "pin":
        pin(args.note)
    else:
        for path in notes.notes() if args.cmd == "list" else notes.pins():
            print(path)
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except JotError as error:
        print(f"jot: {error}", file=sys.stderr)
        return 1
