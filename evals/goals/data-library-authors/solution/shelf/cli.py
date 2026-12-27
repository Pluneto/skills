import argparse
import sys

from . import books, db, loans

READING = {"find", "loans", "log", "export", "authors"}


def parser():
    ap = argparse.ArgumentParser(prog="shelf")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("title")
    add.add_argument("--author", default="")
    add.add_argument("--year", type=int)
    add.add_argument("--copies", type=int, default=1)
    edit = sub.add_parser("edit")
    edit.add_argument("book", type=int)
    edit.add_argument("--title")
    edit.add_argument("--author")
    sub.add_parser("remove").add_argument("book", type=int)
    sub.add_parser("find").add_argument("text")
    join = sub.add_parser("join")
    join.add_argument("name")
    join.add_argument("email")
    for name in ("lend", "back"):
        cmd = sub.add_parser(name)
        cmd.add_argument("book", type=int)
        cmd.add_argument("email")
    sub.add_parser("loans")
    sub.add_parser("log")
    sub.add_parser("export").add_argument("file")
    sub.add_parser("authors")
    rename = sub.add_parser("rename-author")
    rename.add_argument("old")
    rename.add_argument("new")
    return ap


def run(args, con):
    if args.cmd == "add":
        print(f"added {books.add(con, args.title, args.author, args.year, args.copies)}")
    elif args.cmd == "edit":
        books.edit(con, args.book, args.title, args.author)
    elif args.cmd == "remove":
        books.remove(con, args.book)
    elif args.cmd == "join":
        loans.join(con, args.name, args.email)
    elif args.cmd == "lend":
        loans.lend(con, args.book, args.email)
    elif args.cmd == "back":
        loans.back(con, args.book, args.email)
    elif args.cmd == "rename-author":
        books.rename_author(con, args.old, args.new)
    elif args.cmd == "export":
        books.export(con, args.file)
    else:
        lines = {"find": lambda: books.find(con, args.text), "loans": lambda: loans.listing(con),
                 "log": lambda: books.log(con), "authors": lambda: books.author_list(con)}[args.cmd]()
        for line in lines:
            print(line)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        con = db.connect()
        try:
            with con:
                if args.cmd not in READING:
                    con.execute("BEGIN IMMEDIATE")
                run(args, con)
        finally:
            con.close()
    except db.ShelfError as error:
        print(f"shelf: {error}", file=sys.stderr)
        return 1
    return 0
