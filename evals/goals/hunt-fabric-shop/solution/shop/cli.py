import argparse
import sqlite3
import sys

from . import fabrics, orders, rolls
from .amounts import show
from .database import connect
from .days import checked
from .errors import Refused
from .server import serve

COMMANDS = {
    "fabric": ("code", "name", "price"), "price": ("code", "price"), "receive": ("code", "metres"), "stock": (), "stocktake": ("roll", "metres"),
    "remove": ("roll",), "sell": ("code", "metres"), "open": (), "pickup": ("number",), "cancel": ("number",), "change": ("number", "line", "metres"), "tidy": (), "renumbered": (), "day": ("day",), "serve": (),
}


def parser():
    ap = argparse.ArgumentParser(prog="shop")
    ap.add_argument("db")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, arguments in COMMANDS.items():
        command = sub.add_parser(name)
        for argument in arguments:
            command.add_argument(argument, type=int if argument in ("roll", "line") else str)
    sub.choices["price"].add_argument("--from", dest="day")
    sub.choices["serve"].add_argument("--port", type=int, default=8080)
    return ap


def answer(db, args):
    match args.cmd:
        case "fabric":
            fabrics.add(db, args.code, args.name, args.price)
        case "price":
            fabrics.set_price(db, args.code, args.price, args.day)
        case "receive":
            return [f"roll {rolls.receive(db, args.code, args.metres)}"]
        case "stock":
            return rolls.stock(db)
        case "stocktake":
            rolls.stocktake(db, args.roll, args.metres)
        case "remove":
            rolls.remove(db, args.roll)
        case "sell":
            return [orders.sell(db, args.code, args.metres)]
        case "open":
            return orders.open_orders(db)
        case "pickup":
            return [orders.pickup(db, args.number)]
        case "cancel":
            orders.cancel(db, args.number)
            return [f"cancelled {args.number}"]
        case "change":
            old, new, _, amount = orders.change(db, args.number, args.line, args.metres)
            return [f"changed {args.number} line {args.line}: {show(old)} -> {show(new)} m, {show(amount)}"]
        case "renumbered":
            return orders.renumbered(db)
        case "tidy":
            return [f"expired {orders.tidy(db)}"]
        case "day":
            return [orders.day(db, checked(args.day))]
    return []


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.cmd == "serve":
            serve(args.db, args.port)
        db = connect(args.db)
        for line in answer(db, args):
            print(line)
        db.close()
    except (Refused, ValueError, OSError, sqlite3.Error) as problem:
        print(problem, file=sys.stderr)
        return 3 if args.cmd == "change" and getattr(problem, "code", None) == "not_enough" else 2
    return 0
