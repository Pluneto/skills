import argparse
import re
import sys
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from pathlib import Path

from subs import files, vtt
from subs.check import problems
from subs.model import Document, SubsError, read_time, shift


def seconds(text):
    try:
        ms = Decimal(text) * 1000
        if ms != int(ms):
            raise ValueError
    except (InvalidOperation, ValueError, OverflowError):
        raise argparse.ArgumentTypeError(f"{text} is not a number of seconds with at most three decimals") from None
    return int(ms)


def moment(text):
    match = re.fullmatch(r"((?:\d{1,3}:)?\d{1,2}:\d\d)(?:[.,](\d{1,3}))?", text)
    clock = match and (match[1] if len(match[1].split(":")[-2]) == 2 else "0" + match[1])
    ms = read_time(f"{clock}.{match[2] or 0}") if match else None
    if ms is None:
        raise argparse.ArgumentTypeError(f"{text} is not a time such as 1:02:03.5 or 02:03")
    return ms


def output(text):
    if Path(text).suffix.lower() not in (".srt", ".vtt"):
        raise argparse.ArgumentTypeError(f"{text} must end in .srt or .vtt")
    return text


def put(document, ends, out):
    if out:
        document = files.convert(document, Path(out).suffix.lower()[1:])
    text = files.show(document).replace("\n", ends)
    if out:
        files.save(out, text)
    else:
        sys.stdout.buffer.write(text.encode("utf-8"))


def left_out(count):
    if count:
        print(f"left out {count} subtitles that end before the start", file=sys.stderr)


def do_check(args):
    document, _ = files.read(args.file)
    found = problems(document.cues)
    for line, message in found:
        print(f"{args.file}:{line}: {message}")
    return 1 if found else 0


def do_shift(args):
    document, ends = files.read(args.file)
    moved, dropped = move(document, args.seconds, args.since)
    put(moved, ends, args.out)
    left_out(dropped)
    return 0


def move(document, ms, since=0):
    text = (lambda t: vtt.move_stamps(t, ms)) if document.kind == "vtt" else (lambda t: t)
    cues, dropped = shift(document.cues, ms, since, text)
    return replace(document, cues=cues), dropped


def do_convert(args):
    put(*files.read(args.file), args.out)
    return 0


def do_join(args):
    kind = Path(args.out).suffix.lower()[1:]
    parts = [files.read(path) for path in args.files]
    moved = [files.convert(move(part, at)[0], kind) for (part, _), at in zip(parts, [0, *args.at])]
    cues, waiting = [], ()
    for part in moved:
        if waiting and part.cues:
            first = min(part.cues, key=lambda c: c.start)
            part.cues[part.cues.index(first)] = replace(first, notes=(*waiting, *first.notes))
            waiting = ()
        cues += part.cues
        waiting += part.closing
    put(Document(kind, cues, moved[0].header, tuple(block for part in moved for block in part.opening), waiting),
        parts[0][1], args.out)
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
    command.add_argument("--from", dest="since", type=moment, default=0, metavar="TIME")
    command.add_argument("-o", "--out", type=output)
    command.set_defaults(do=do_shift)
    command = commands.add_parser("convert", help="change the format")
    command.add_argument("file")
    command.add_argument("-o", "--out", type=output, required=True)
    command.set_defaults(do=do_convert)
    command = commands.add_parser("join", help="put the parts of a film together")
    command.add_argument("files", nargs="+")
    command.add_argument("--at", type=moment, action="append", default=[], metavar="TIME")
    command.add_argument("-o", "--out", type=output, required=True)
    command.set_defaults(do=do_join)
    args = ap.parse_args(argv)
    if args.do is do_join and (len(args.files) < 2 or len(args.at) != len(args.files) - 1):
        ap.error("join needs at least two files and one --at for each file after the first")
    try:
        return args.do(args)
    except SubsError as error:
        print(f"subs: {error}", file=sys.stderr)
        return 1
