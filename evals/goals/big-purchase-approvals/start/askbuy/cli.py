import argparse
import sys

from . import database, lists, people, requests
from .errors import AskError
from .values import parse_amount, parse_year

STATUSES = ("open", "approved", "rejected", "bought")


def parser():
    ap = argparse.ArgumentParser(prog="askbuy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    person = sub.add_parser("person").add_subparsers(dest="action", required=True)
    add = person.add_parser("add")
    add.add_argument("name")
    add.add_argument("--role", choices=people.ROLES, default="member")
    add.add_argument("--team", required=True)
    role = person.add_parser("role")
    role.add_argument("name")
    role.add_argument("role", choices=people.ROLES)
    person.add_parser("leave").add_argument("name")
    person.add_parser("list")
    ask = sub.add_parser("ask")
    ask.add_argument("title")
    ask.add_argument("amount")
    ask.add_argument("--team")
    for name in ("show", "approve"):
        sub.add_parser(name).add_argument("number", type=int)
    listing = sub.add_parser("list")
    listing.add_argument("--status", choices=STATUSES)
    listing.add_argument("--team")
    reject = sub.add_parser("reject")
    reject.add_argument("number", type=int)
    reject.add_argument("reason")
    bought = sub.add_parser("bought")
    bought.add_argument("number", type=int)
    bought.add_argument("price")
    sub.add_parser("log").add_argument("number", type=int, nargs="?")
    export = sub.add_parser("export")
    export.add_argument("year")
    export.add_argument("file")
    return ap


def show(con, args):
    if args.cmd == "person" and args.action == "list":
        return people.listing(con)
    if args.cmd == "show":
        return lists.show(con, args.number)
    if args.cmd == "list":
        return lists.listing(con, args.status, args.team)
    if args.cmd == "log":
        return lists.log(con, args.number)
    return None


def change(con, args):
    if args.cmd == "person":
        if args.action == "add":
            people.add(con, args.name, args.role, args.team)
        elif args.action == "role":
            people.set_role(con, args.name, args.role)
        else:
            people.leave(con, args.name)
    elif args.cmd == "ask":
        return f"request {requests.ask(con, args.title, parse_amount(args.amount), args.team)}"
    elif args.cmd == "approve":
        requests.decide(con, args.number, "approve")
    elif args.cmd == "reject":
        if not args.reason.strip():
            raise AskError("a reason is needed to reject")
        requests.decide(con, args.number, "reject", args.reason.strip())
    else:
        requests.bought(con, args.number, parse_amount(args.price))
    return None


def run(con, args):
    if args.cmd == "export":
        lists.export(con, parse_year(args.year), args.file)
        return
    lines = show(con, args)
    if lines is not None:
        for line in lines:
            print(line)
        return
    with database.changing(con):
        message = change(con, args)
    if message:
        print(message)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        con = database.connect()
        try:
            run(con, args)
        finally:
            con.close()
    except AskError as error:
        print(f"askbuy: {error}", file=sys.stderr)
        return 1
    return 0
