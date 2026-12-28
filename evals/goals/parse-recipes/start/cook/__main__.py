import argparse
import sys

from cook.reading import card
from cook.recipe import CookError, load


def do_show(args):
    print(card(load(args.file)))
    return 0


def do_check(args):
    found = [f"{path}:{line}: {message}" for path in args.files for line, message in load(path).problems]
    for line in found:
        print(line)
    return 1 if found else 0


def main():
    ap = argparse.ArgumentParser(prog="cook")
    commands = ap.add_subparsers(required=True)
    command = commands.add_parser("show", help="print a recipe for reading")
    command.add_argument("file")
    command.set_defaults(do=do_show)
    command = commands.add_parser("check", help="look for lines that make no sense")
    command.add_argument("files", nargs="+")
    command.set_defaults(do=do_check)
    args = ap.parse_args()
    try:
        return args.do(args)
    except CookError as error:
        print(f"cook: {error}", file=sys.stderr)
        return 1


sys.exit(main())
