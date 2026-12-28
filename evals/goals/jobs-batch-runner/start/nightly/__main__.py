import argparse
import json
import sys

from .queue import Queue, UnknownJob
from .worker import work


def parser():
    ap = argparse.ArgumentParser(prog="nightly")
    ap.add_argument("--db", default="nightly.db")
    commands = ap.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add")
    add.add_argument("--name")
    add.add_argument("command", nargs="+")
    worker = commands.add_parser("work")
    worker.add_argument("--drain", action="store_true")
    commands.add_parser("list")
    for name in ("show", "log"):
        commands.add_parser(name).add_argument("id", type=int)
    return ap


def main():
    args = parser().parse_args()
    queue = Queue(args.db)
    try:
        if args.action == "add":
            print(queue.add(args.command, args.name))
        elif args.action == "work":
            work(queue, args.drain)
        elif args.action == "list":
            for job in queue.jobs():
                print(job["id"], job["status"], job["name"], sep="\t")
        elif args.action == "show":
            print(json.dumps(queue.show(args.id)))
        elif args.action == "log":
            sys.stdout.buffer.write(queue.output(args.id))
    except UnknownJob as unknown:
        print(f"nightly: unknown job {unknown}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
