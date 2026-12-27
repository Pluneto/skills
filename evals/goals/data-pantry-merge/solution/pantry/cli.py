import argparse
import sys

from . import history, items, store


def amount(text):
    if not text.isascii() or not text.isdigit():
        raise ValueError(text)
    return int(text)


def parser():
    ap = argparse.ArgumentParser(prog="pantry")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("buy", "use", "count", "min"):
        cmd = sub.add_parser(name)
        cmd.add_argument("item")
        cmd.add_argument("amount", type=amount)
        if name == "buy":
            cmd.add_argument("--unit")
    place = sub.add_parser("place")
    place.add_argument("item")
    place.add_argument("place")
    rename = sub.add_parser("rename")
    rename.add_argument("item")
    rename.add_argument("new")
    sub.add_parser("rm").add_argument("item")
    sub.add_parser("merge").add_argument("other")
    sub.add_parser("list")
    sub.add_parser("shopping")
    return ap


def values(args):
    if args.cmd == "buy":
        return args.item, args.amount, args.unit
    second = {"place": "place", "rename": "new"}.get(args.cmd, "amount")
    return (args.item,) if args.cmd == "rm" else (args.item, getattr(args, second))


def run(args):
    data = store.load()
    if args.cmd in ("list", "shopping"):
        for line in (items.listing if args.cmd == "list" else items.shopping)(data["items"]):
            print(line)
        return
    if args.cmd == "merge":
        if not history.merge(data, store.read(args.other)):
            return
    else:
        history.enter(data, args.cmd, *values(args))
    store.save(data)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except store.PantryError as error:
        print(f"pantry: {error}", file=sys.stderr)
        return 1
    return 0
