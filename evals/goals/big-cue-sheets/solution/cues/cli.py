import argparse
import re
import sys

from . import convert, edit, overview, stage
from .errors import CueError, Problems
from .sheet import load, parse_changes
from .values import parse_number, parse_seconds, parse_time, show_number, show_time


def shift(text):
    if not re.fullmatch(r"[+-][0-9]+", text):
        raise ValueError(text)
    return int(text)


def parser():
    ap = argparse.ArgumentParser(prog="cues")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("files", nargs="+")
    sub.add_parser("show").add_argument("file")
    state = sub.add_parser("state")
    state.add_argument("file")
    state.add_argument("number", type=parse_number)
    add = sub.add_parser("add")
    add.add_argument("file")
    add.add_argument("number", type=parse_number)
    add.add_argument("time", type=parse_time, nargs="?")
    add.add_argument("changes", type=parse_changes)
    add.add_argument("--note", default="")
    add.add_argument("--fade", type=parse_seconds)
    add.add_argument("--after", type=parse_seconds)
    remove = sub.add_parser("remove")
    remove.add_argument("file")
    remove.add_argument("number", type=parse_number)
    retime = sub.add_parser("retime")
    retime.add_argument("file")
    retime.add_argument("seconds", type=shift)
    retime.add_argument("--from", dest="start", type=parse_number)
    sub.add_parser("lights").add_argument("file")
    compare = sub.add_parser("compare")
    compare.add_argument("file")
    compare.add_argument("other")
    change = sub.add_parser("convert")
    change.add_argument("file")
    change.add_argument("--to", type=int, choices=(1, 2), required=True)
    change.add_argument("-o", dest="out")
    change.add_argument("--lossy", action="store_true")
    return ap


def show(sheet):
    for cue in sheet.cues:
        parts = [show_number(cue.number), show_time(cue.time)]
        if cue.fade is not None:
            parts.append(f"fade {show_number(cue.fade)}")
        parts.append(edit.write_changes(cue.changes))
        print("  ".join(parts + ([cue.note] if cue.note else [])))


def state(sheet, number):
    last = sheet.find(number)
    levels = next(levels for cue, _, levels in stage.each(sheet) if cue is last)
    for name in sorted(levels):
        print(f"{name} {levels[name]}")


def print_problems(file, problems):
    for line, text in problems.found:
        print(f"{file}:{line}: {text}")


def check(files):
    code = 0
    for file in files:
        try:
            load(file)
        except Problems as problems:
            print_problems(file, problems)
            code = 1
    return code


def load_other(file):
    try:
        return load(file)
    except Problems as problems:
        raise CueError(f"{file} has problems, see `check`") from problems


def run(args):
    if args.cmd == "check":
        return check(args.files)
    sheet = load(args.file)
    if args.cmd == "show":
        show(sheet)
    elif args.cmd == "state":
        state(sheet, args.number)
    elif args.cmd == "lights":
        for line in overview.lights(sheet):
            print(line)
    elif args.cmd == "compare":
        found = list(overview.compare(sheet, load_other(args.other)))
        for line in found:
            print(line)
        return 1 if found else 0
    elif args.cmd == "add":
        edit.add(sheet, args.number, args.time, args.changes, args.note, args.fade, args.after)
    elif args.cmd == "convert":
        message = convert.convert(sheet, args.to, args.out, args.lossy)
        if message:
            print(message)
    elif args.cmd == "remove":
        edit.remove(sheet, args.number)
    else:
        edit.retime(sheet, args.seconds, args.start)
    return 0


def main(argv=None):
    ap = parser()
    args = ap.parse_args(argv)
    if args.cmd == "add" and (args.time is None) == (args.after is None):
        ap.error("add needs either a time or --after")
    try:
        return run(args)
    except Problems as problems:
        print_problems(args.file, problems)
        return 1
    except CueError as error:
        print(f"cues: {error}", file=sys.stderr)
        return 1
