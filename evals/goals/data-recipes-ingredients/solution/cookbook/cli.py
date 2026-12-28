import argparse
import sys

from . import CookbookError, files, ingredients, migrate, recipe


def positive(text):
    number = int(text)
    if number < 1:
        raise ValueError(text)
    return number


def parser():
    ap = argparse.ArgumentParser(prog="cookbook")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    show = sub.add_parser("show")
    show.add_argument("name")
    show.add_argument("--serves", type=positive)
    add = sub.add_parser("add")
    add.add_argument("title")
    add.add_argument("--serves", type=positive)
    add.add_argument("--ingredient", action="append", default=[])
    add.add_argument("--step", action="append", default=[])
    rate = sub.add_parser("rate")
    rate.add_argument("name")
    rate.add_argument("stars", type=int, choices=range(1, 6))
    shopping = sub.add_parser("shopping")
    shopping.add_argument("names", nargs="+")
    sub.add_parser("migrate").add_argument("--dry-run", action="store_true")
    return ap


def listing():
    problems = 0
    for name in files.names():
        try:
            print(f"{name}  {files.load(name)['title']}")
        except CookbookError as error:
            print(f"cookbook: {error}", file=sys.stderr)
            problems = 1
    return problems


def add(args):
    name = files.slug(args.title)
    if files.file_of(name).exists():
        raise CookbookError(f"{name} exists already")
    made = {"version": files.NEWEST, "title": args.title,
            "ingredients": [{"group": None, "items": [ingredients.parse(line) for line in args.ingredient]}],
            "steps": args.step}
    if args.serves:
        made["serves"] = args.serves
    files.save(name, made)
    print(f"added {name}")


def rate(args):
    data = files.load(args.name)
    data["rating"] = args.stars
    files.save(args.name, data)
    print(f"rated {args.name}")


def run(args):
    if args.cmd == "list":
        return listing()
    if args.cmd == "migrate":
        return migrate.migrate_all(args.dry_run)
    if args.cmd == "add":
        add(args)
    elif args.cmd == "rate":
        rate(args)
    elif args.cmd == "show":
        print("\n".join(recipe.show(files.load(args.name), args.serves)))
    else:
        print("\n".join(recipe.shopping([files.load(name) for name in args.names])))
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except CookbookError as error:
        print(f"cookbook: {error}", file=sys.stderr)
        return 1
