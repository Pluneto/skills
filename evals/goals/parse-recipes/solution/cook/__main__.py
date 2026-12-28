import argparse
import re
import sys

from cook.reading import card
from cook.recipe import CookError, load
from cook.scaling import scaled
from cook.shopping import shopping_list


def people(text):
    if not re.fullmatch(r"0*[1-9][0-9]{0,5}", text):
        raise argparse.ArgumentTypeError(f"{text} is not a number of people")
    return int(text)


def order(text):
    match = re.fullmatch(r"(.+):([0-9]+)", text)
    return (match[1], people(match[2])) if match else (text, None)


def do_scale(args):
    sys.stdout.buffer.write(scaled(args.file, args.serves).encode("utf-8"))
    return 0


def do_shop(args):
    for line in shopping_list(args.files):
        print(line)
    return 0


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
    command = commands.add_parser("scale", help="print a recipe for another number of people")
    command.add_argument("file")
    command.add_argument("--serves", type=people, required=True, metavar="N")
    command.set_defaults(do=do_scale)
    command = commands.add_parser("shop", help="print a shopping list")
    command.add_argument("files", nargs="+", type=order, metavar="FILE[:N]")
    command.set_defaults(do=do_shop)
    args = ap.parse_args()
    try:
        return args.do(args)
    except CookError as error:
        print(f"cook: {error}", file=sys.stderr)
        return 1


sys.exit(main())
