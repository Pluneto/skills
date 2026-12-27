import argparse
import re
import sys

from conf.check import problems
from conf.parser import NAME, ConfError, effective, load


def key(text):
    if not re.fullmatch(rf"{NAME}(\.{NAME})*", text):
        raise argparse.ArgumentTypeError(f"{text} is not a key such as north.temp_min")
    return text.lower()


def do_get(args):
    setting = effective(load(args.file)).get(args.key)
    if setting is None:
        raise ConfError(f"{args.key} is not set")
    print(setting.value)
    return 0


def do_list(args):
    for setting in effective(load(args.file)).values():
        print(f"{setting.key} = {setting.value}")
    return 0


def do_check(args):
    found = problems(effective(load(args.file)))
    for setting, message in found:
        print(f"{setting.path}:{setting.line}: {message}")
    return 1 if found else 0


def main():
    ap = argparse.ArgumentParser(prog="conf")
    commands = ap.add_subparsers(required=True)
    for name, do, words in (("get", do_get, "print one value"), ("list", do_list, "print all settings"),
                            ("check", do_check, "look for values that make no sense")):
        command = commands.add_parser(name, help=words)
        command.add_argument("file")
        if name == "get":
            command.add_argument("key", type=key)
        command.set_defaults(do=do)
    args = ap.parse_args()
    try:
        return args.do(args)
    except ConfError as error:
        print(f"conf: {error}", file=sys.stderr)
        return 1


sys.exit(main())
