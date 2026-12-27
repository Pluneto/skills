import argparse
import sys

from . import budgets, database, deputies, lists, people, requests
from .errors import AskError
from .values import parse_amount, parse_day, parse_year

STATUSES = ("open", "approved", "rejected", "bought", "withdrawn")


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
    for name in ("show", "approve", "withdraw"):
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
    change = sub.add_parser("change")
    change.add_argument("number", type=int)
    change.add_argument("amount")
    deputy = sub.add_parser("deputy")
    deputy.add_argument("days", nargs="*", metavar="NAME FROM TO")
    deputy.add_argument("--end", action="store_true")
    budget = sub.add_parser("budget")
    for name in ("team", "year", "amount"):
        budget.add_argument(name)
    sub.add_parser("budgets").add_argument("year")
    sub.add_parser("todo")
    return ap


def show(con, args):
    if args.cmd == "person" and args.action == "list":
        return people.listing(con)
    if args.cmd == "show":
        return lists.show(con, args.number)
    if args.cmd == "list":
        return lists.listing(con, args.status, args.team)
    if args.cmd == "todo":
        return lists.todo(con)
    if args.cmd == "budgets":
        return budgets.listing(con, parse_year(args.year))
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
        return requests.decide(con, args.number, "approve")
    elif args.cmd == "change":
        return requests.change(con, args.number, parse_amount(args.amount))
    elif args.cmd == "withdraw":
        requests.withdraw(con, args.number)
    elif args.cmd == "deputy":
        if args.end:
            deputies.end(con)
        else:
            deputies.appoint(con, args.days[0], parse_day(args.days[1]), parse_day(args.days[2]))
    elif args.cmd == "budget":
        budgets.set_budget(con, args.team, parse_year(args.year), parse_amount(args.amount))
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
    ap = parser()
    args = ap.parse_args(argv)
    if args.cmd == "deputy" and len(args.days) != (0 if args.end else 3):
        ap.error("deputy needs NAME FROM TO, or --end")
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
