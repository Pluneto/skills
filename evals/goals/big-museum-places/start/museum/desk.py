import argparse
import sys

from .collection import Collection
from .programs import guarded


def parser():
    ap = argparse.ArgumentParser(prog="museum.desk")
    ap.add_argument("collection")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def command(name, *arguments):
        one = sub.add_parser(name)
        for argument in arguments:
            one.add_argument(argument)
        return one

    command("add", "id", "title", "place").add_argument("--size", type=int, default=1)
    command("show", "id")
    sub.add_parser("find").add_argument("words", nargs="+")
    command("move", "id", "place")
    command("lend", "id", "to", "until")
    command("back", "id")
    command("places")
    command("add-place", "place").add_argument("--capacity", type=int)
    command("rename-place", "place", "name")
    command("remove-place", "place")
    return ap


def show(found):
    yield f"{found['id']}  {found['title']}"
    yield f"place  {found['place']}"
    if found["loan"]:
        yield f"loan   {found['loan']['to']} until {found['loan']['until']}"


def answer(collection, args):
    if args.cmd == "show":
        return show(collection.get(args.id))
    if args.cmd == "find":
        return [f"{found['id']}  {found['title']}" for found in collection.find(" ".join(args.words))]
    if args.cmd == "places":
        return [f"{p['place']}  {p['used']}" + ("" if p["capacity"] is None else f" of {p['capacity']}")
                for p in collection.places()]
    if args.cmd == "add":
        collection.add(args.id, args.title, args.place, args.size)
    elif args.cmd == "move":
        collection.move(args.id, args.place)
    elif args.cmd == "lend":
        collection.lend(args.id, args.to, args.until)
    elif args.cmd == "back":
        collection.bring_back(args.id)
    elif args.cmd == "add-place":
        collection.add_place(args.place, args.capacity)
    elif args.cmd == "rename-place":
        collection.rename_place(args.place, args.name)
    else:
        collection.remove_place(args.place)
    return ["done"]


def main(argv=None):
    args = parser().parse_args(argv)

    def work():
        for line in answer(Collection(args.collection), args):
            print(line)

    return guarded(work)


if __name__ == "__main__":
    sys.exit(main())
