import argparse
import sys

from . import items, store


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
    sub.add_parser("list")
    sub.add_parser("shopping")
    return ap


def change(args, found):
    if args.cmd == "buy":
        items.buy(found, args.item, args.amount, args.unit)
    elif args.cmd == "use":
        items.use(found, args.item, args.amount)
    elif args.cmd == "count":
        items.count(found, args.item, args.amount)
    elif args.cmd == "min":
        items.set_min(found, args.item, args.amount)
    elif args.cmd == "place":
        items.place(found, args.item, args.place)
    elif args.cmd == "rename":
        items.rename(found, args.item, args.new)
    else:
        items.remove(found, args.item)


def run(args):
    data = store.load()
    if args.cmd in ("list", "shopping"):
        for line in (items.listing if args.cmd == "list" else items.shopping)(data["items"]):
            print(line)
        return
    change(args, data["items"])
    store.save(data)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except store.PantryError as error:
        print(f"pantry: {error}", file=sys.stderr)
        return 1
    return 0
