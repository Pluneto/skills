import argparse
import json
import math
import signal
import sys
import threading

from .queue import Ended, Queue, UnknownJob
from .worker import work


def count(text):
    value = int(text)
    if value < 0:
        raise ValueError
    return value


def seconds(text):
    value = float(text)
    if value < 0 or not math.isfinite(value):
        raise ValueError
    return value


def lease_seconds(text):
    if not seconds(text):
        raise ValueError
    return seconds(text)


def stop_on_sigterm():
    stopping = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stopping.set())
    return stopping


def parser():
    ap = argparse.ArgumentParser(prog="nightly")
    ap.add_argument("--db", default="nightly.db")
    commands = ap.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add")
    add.add_argument("--name")
    add.add_argument("--after", type=int, action="append", default=[], metavar="ID")
    add.add_argument("--retries", type=count, default=0)
    add.add_argument("--retry-wait", type=seconds, default=60, metavar="SECONDS")
    add.add_argument("command", nargs="+")
    worker = commands.add_parser("work")
    worker.add_argument("--drain", action="store_true")
    worker.add_argument("--lease", type=lease_seconds, default=60, metavar="SECONDS")
    commands.add_parser("list")
    for name in ("show", "log", "cancel"):
        commands.add_parser(name).add_argument("id", type=int)
    return ap


def main():
    args = parser().parse_args()
    queue = Queue(args.db)
    try:
        if args.action == "add":
            print(queue.add(args.command, args.name, args.after, args.retries, args.retry_wait))
        elif args.action == "work":
            work(queue, args.drain, args.lease, stop_on_sigterm())
        elif args.action == "list":
            for job in queue.jobs():
                print(job["id"], job["status"], job["name"], sep="\t")
        elif args.action == "show":
            print(json.dumps(queue.show(args.id)))
        elif args.action == "log":
            sys.stdout.buffer.write(queue.output(args.id))
        elif args.action == "cancel":
            queue.cancel(args.id)
    except Ended as ended:
        print(f"nightly: {ended}", file=sys.stderr)
        return 1
    except UnknownJob as unknown:
        print(f"nightly: unknown job {unknown}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
