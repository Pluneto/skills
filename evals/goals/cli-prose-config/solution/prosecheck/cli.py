import argparse
import subprocess
import sys

from . import checks, files, settings
from .errors import ProseError


def parser():
    ap = argparse.ArgumentParser(prog="prosecheck")
    sub = ap.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("files", nargs="*")
    for name, default in settings.DEFAULTS.items():
        action = argparse.BooleanOptionalAction if isinstance(default, bool) else "store"
        check.add_argument("--" + name.replace("_", "-"), action=action)
    check.add_argument("--view", action="store_true")
    fix = sub.add_parser("fix")
    fix.add_argument("files", nargs="+")
    config = sub.add_parser("config").add_subparsers(dest="action", required=True)
    config.add_parser("list")
    for action in ("set", "unset"):
        change = config.add_parser(action)
        change.add_argument("--mine", action="store_true")
        change.add_argument("name")
        if action == "set":
            change.add_argument("value")
    return ap


def check(args):
    values = settings.load(args)
    words = checks.word_list(values)
    lines = [f"{path}:{number}: {problem}" for path in files.find(args.files, values["ignore"])
             for number, problem in checks.check(files.read(path), values, words)]
    text = "".join(line + "\n" for line in lines)
    if args.view:
        if not values["viewer"]:
            raise ProseError("no viewer is set")
        try:
            subprocess.run(settings.command(values["viewer"]), input=text, text=True)
        except OSError as error:
            raise ProseError(f"viewer does not start: {error}")
    else:
        print(text, end="")
    return 1 if lines and values["strict"] else 0


def fix(args):
    for name in args.files:
        old = files.read(name)
        new = checks.fix(old)
        if new != old:
            files.replace(name, new)
            print(f"fixed {name}")
    return 0


def config(args):
    if args.action == "list":
        for line in settings.listing():
            print(line)
    else:
        settings.change(args.name, args.value if args.action == "set" else None, args.mine)
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return {"check": check, "fix": fix, "config": config}[args.cmd](args)
    except ProseError as error:
        print(f"prosecheck: {error}", file=sys.stderr)
        return 2
