import argparse
import sys

from .commands import Store
from .snapshots import Unknown


def main(argv=None):
    ap = argparse.ArgumentParser(prog="keep")
    ap.add_argument("store")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("create").add_argument("folder")
    restore = sub.add_parser("restore")
    restore.add_argument("id")
    restore.add_argument("target")
    for name in ("pin", "forget"):
        sub.add_parser(name).add_argument("id")
    sub.add_parser("prune").add_argument("--last", type=int, required=True)
    for name in ("list", "verify", "stats"):
        sub.add_parser(name)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="surrogateescape")
    args = vars(ap.parse_args(argv))
    store, command = Store(args.pop("store")), args.pop("cmd")
    try:
        return getattr(store, command)(**{"ident" if k == "id" else k: v for k, v in args.items()})
    except Unknown as problem:
        print(problem, file=sys.stderr)
        return 2
