import argparse
import sys
from decimal import Decimal, InvalidOperation

from subs import files, srt
from subs.check import problems
from subs.model import SubsError, shift


def seconds(text):
    try:
        ms = Decimal(text) * 1000
        if ms != int(ms):
            raise ValueError
    except (InvalidOperation, ValueError, OverflowError):
        raise argparse.ArgumentTypeError(f"{text} is not a number of seconds with at most three decimals") from None
    return int(ms)


def put(cues, ends, out):
    text = srt.write(cues).replace("\n", ends)
    if out:
        files.save(out, text)
    else:
        sys.stdout.buffer.write(text.encode("utf-8"))


def left_out(count):
    if count:
        print(f"left out {count} subtitles that end before the start", file=sys.stderr)


def do_check(args):
    cues, _ = files.read(args.file)
    found = problems(cues)
    for line, message in found:
        print(f"{args.file}:{line}: {message}")
    return 1 if found else 0


def do_shift(args):
    cues, ends = files.read(args.file)
    moved, dropped = shift(cues, args.seconds)
    put(moved, ends, args.out)
    left_out(dropped)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="subs")
    commands = ap.add_subparsers(required=True)
    command = commands.add_parser("check", help="look for problems")
    command.add_argument("file")
    command.set_defaults(do=do_check)
    command = commands.add_parser("shift", help="move all subtitles")
    command.add_argument("file")
    command.add_argument("seconds", type=seconds)
    command.add_argument("-o", "--out")
    command.set_defaults(do=do_shift)
    args = ap.parse_args(argv)
    try:
        return args.do(args)
    except SubsError as error:
        print(f"subs: {error}", file=sys.stderr)
        return 1
