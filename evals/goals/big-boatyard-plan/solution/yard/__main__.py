import argparse
import sys

from yard import YardError, load, make_plan, show
from yard.clock import as_datetime
from yard.jobfile import read_day, read_moment


def day(text):
    moment = read_moment(text)
    found = read_day(text) if moment is None else as_datetime(moment)
    if found is None:
        raise argparse.ArgumentTypeError(f"{text} is not a day such as 2026-03-02, or a day and an hour such as 2026-03-02 11")
    return found


def planned(args):
    work = load(args.file)
    try:
        return make_plan(work, args.begins)
    except YardError as error:
        raise YardError([f"{args.file}: {problem}" for problem in error.problems]) from None


def number(text):
    if not text.isdecimal() or not 1 <= int(text) <= 53:
        raise argparse.ArgumentTypeError(f"{text} is not a number of weeks")
    return int(text)


def do_plan(args):
    plan = planned(args)
    lines = [show.plan_json(plan)] if args.json else show.plan_lines(plan)
    print("".join(f"{line}\n" for line in lines), end="")
    return 0


def do_late(args):
    lines = show.late_lines(planned(args))
    print("".join(f"{line}\n" for line in lines), end="")
    return 3 if lines else 0


def do_load(args):
    print("\n".join(show.load_lines(planned(args), args.weeks)))
    return 0


def do_boats(args):
    print("".join(f"{line}\n" for line in show.boat_lines(planned(args))), end="")
    return 0


def do_check(args):
    load(args.file)
    return 0


def main():
    ap = argparse.ArgumentParser(prog="yard")
    commands = ap.add_subparsers(required=True)
    for name, do, words in (("plan", do_plan, "print the plan"), ("late", do_late, "print what is late"),
                            ("load", do_load, "print how busy everybody is"), ("boats", do_boats, "print when each boat can leave"), ("check", do_check, "look for mistakes in the file")):
        command = commands.add_parser(name, help=words)
        command.add_argument("file")
        if name != "check":
            command.add_argument("--from", dest="begins", type=day, required=True, metavar="DAY")
        if name == "plan":
            command.add_argument("--json", action="store_true")
        if name == "load":
            command.add_argument("--weeks", type=number, default=1)
        command.set_defaults(do=do)
    args = ap.parse_args()
    try:
        return args.do(args)
    except YardError as error:
        print("\n".join(error.problems), file=sys.stdout if args.do is do_check else sys.stderr)
        return 1


sys.exit(main())
