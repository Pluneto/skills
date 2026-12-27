import argparse
import shlex
import subprocess
import sys

from . import checks, files, settings
from .errors import ProseError


def parser():
    ap = argparse.ArgumentParser(prog="prosecheck")
    sub = ap.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("files", nargs="*")
    check.add_argument("--max-length", type=int)
    check.add_argument("--strict", action="store_true")
    check.add_argument("--view", action="store_true")
    fix = sub.add_parser("fix")
    fix.add_argument("files", nargs="+")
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
        subprocess.run(shlex.split(values["viewer"]), input=text, text=True)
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


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return check(args) if args.cmd == "check" else fix(args)
    except ProseError as error:
        print(f"prosecheck: {error}", file=sys.stderr)
        return 2
