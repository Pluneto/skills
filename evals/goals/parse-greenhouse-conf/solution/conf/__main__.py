import argparse
import re
import sys

from conf.check import problems
from conf.edit import set_value, unset_value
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
        origin = f"{setting.path}:{setting.line}: " if args.origin else ""
        print(f"{origin}{setting.key} = {setting.value}")
    return 0


def do_set(args):
    set_value(args.file, args.key, args.value)
    return 0


def do_unset(args):
    unset_value(args.file, args.key)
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
                            ("check", do_check, "look for values that make no sense"),
                            ("set", do_set, "change a value"), ("unset", do_unset, "remove a setting")):
        command = commands.add_parser(name, help=words)
        command.add_argument("file")
        if name in ("get", "set", "unset"):
            command.add_argument("key", type=key)
        if name == "set":
            command.add_argument("value")
        if name == "list":
            command.add_argument("--origin", action="store_true", help="show where each value comes from")
        command.set_defaults(do=do)
    given = sys.argv[1:]
    if len(given) == 4 and given[0] == "set" and "--" not in given:
        given.insert(3, "--")
    args = ap.parse_args(given)
    try:
        return args.do(args)
    except (ConfError, OSError) as error:
        print(f"conf: {error}", file=sys.stderr)
        return 1


sys.exit(main())
