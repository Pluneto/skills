import argparse
import sys

from .nightly import run
from .report import report
from .server import build
from .store import Store


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lockers")
    sub = ap.add_subparsers(dest="cmd", required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("data")
    serve.add_argument("--port", type=int, default=8080)
    sub.add_parser("nightly").add_argument("data")
    month = sub.add_parser("report")
    month.add_argument("data")
    month.add_argument("month")
    args = ap.parse_args(argv)
    try:
        store = Store(args.data)
    except OSError as problem:
        print(problem, file=sys.stderr)
        return 2
    if args.cmd == "serve":
        server = build(store, args.port)
        print(f"listening on port {server.server_address[1]}", flush=True)
        server.serve_forever()
    elif args.cmd == "nightly":
        reminded, expired = run(store)
        print(f"{reminded} reminder{'' if reminded == 1 else 's'}, {expired} expired")
    else:
        sys.stdout.write(report(store, args.month))
    return 0
