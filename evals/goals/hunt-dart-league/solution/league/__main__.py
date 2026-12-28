import argparse
import sys

from league import LeagueError, clock, sheets
from league.server import serve
from league.service import Service
from league.store import Store


def day(text):
    try:
        return clock.read_day(text)
    except LeagueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def do_serve(service, args):
    serve(service, args.port)
    return 0


def do_import(service, args):
    problems, imported = sheets.load(service, args.sheet)
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"imported {imported}, refused {len(problems)}")
    return 1 if problems else 0


def do_table(service, args):
    rows, left = service.until(args.season, args.until) if args.until else (service.table(args.season), None)
    if args.until:
        print(f"Season {args.season}, up to {args.until.day} {args.until:%B %Y}")
    for row in rows:
        print(f"{row['rank']}. {row['name']}  {row['points']} pts  {row['legs']}  {row['average']:.2f}")
    if args.until:
        print(f"open: {left}")
    return 0


def main():
    ap = argparse.ArgumentParser(prog="league")
    commands = ap.add_subparsers(required=True)
    for name, do, words in (("serve", do_serve, "run the service"), ("import", do_import, "read results from a sheet"),
                            ("table", do_table, "print a table")):
        command = commands.add_parser(name, help=words)
        command.add_argument("--data", required=True, help="the data folder")
        if name == "serve":
            command.add_argument("--port", type=int, default=8040)
        if name == "import":
            command.add_argument("sheet")
        if name == "table":
            command.add_argument("--season", type=int, required=True)
            command.add_argument("--until", type=day, metavar="DAY", help="the table as it stood at the end of this day")
        command.set_defaults(do=do)
    args = ap.parse_args()
    try:
        return args.do(Service(Store(args.data)), args)
    except (LeagueError, OSError) as error:
        print(f"league: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0


sys.exit(main())
