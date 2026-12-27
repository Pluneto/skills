import argparse
import sys

from . import changes, reports, store
from .errors import LedgerError


def parser():
    ap = argparse.ArgumentParser(prog="ledger")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("date")
    add.add_argument("amount")
    add.add_argument("category")
    add.add_argument("--note", default="")
    listing = sub.add_parser("list")
    listing.add_argument("--month")
    edit = sub.add_parser("edit")
    edit.add_argument("id", type=int)
    for name in ("date", "amount", "category", "note"):
        edit.add_argument("--" + name)
    remove = sub.add_parser("rm")
    remove.add_argument("id", type=int)
    recat = sub.add_parser("recat")
    recat.add_argument("old")
    recat.add_argument("new")
    budget = sub.add_parser("budget")
    budget.add_argument("category")
    budget.add_argument("amount")
    load = sub.add_parser("import")
    load.add_argument("file")
    report = sub.add_parser("report")
    report.add_argument("--month")
    return ap


def change(args, data):
    if args.cmd == "add":
        return f"added {changes.add(data, args.date, args.amount, args.category, args.note)['id']}"
    if args.cmd == "edit":
        return f"changed {changes.edit(data, args.id, args.date, args.amount, args.category, args.note)['id']}"
    if args.cmd == "rm":
        changes.remove(data, args.id)
        return f"removed {args.id}"
    if args.cmd == "recat":
        return f"moved {changes.recategorise(data, args.old, args.new)}"
    if args.cmd == "budget":
        changes.set_budget(data, args.category, args.amount)
        return f"budget {args.category} set"
    return f"imported {changes.import_csv(data, args.file)}"


def run(args):
    if args.cmd in ("list", "report"):
        make = reports.listing if args.cmd == "list" else reports.report
        for line in make(store.load(), args.month):
            print(line)
        return
    with store.locked():
        data = store.load()
        message = change(args, data)
        store.save(data)
    print(message)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except LedgerError as error:
        print(f"ledger: {error}", file=sys.stderr)
        return 1
    return 0
