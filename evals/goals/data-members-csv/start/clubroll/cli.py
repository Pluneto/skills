import argparse
import sys

from . import lists, members, store


def parser():
    ap = argparse.ArgumentParser(prog="clubroll")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("name")
    for name in ("email", "phone", "born"):
        add.add_argument("--" + name, default="")
    sub.add_parser("list").add_argument("--all", action="store_true")
    sub.add_parser("leave").add_argument("no", type=int)
    newsletter = sub.add_parser("newsletter")
    newsletter.add_argument("no", type=int)
    newsletter.add_argument("choice", choices=members.NEWSLETTER)
    sub.add_parser("mailing")
    sub.add_parser("export").add_argument("file")
    return ap


def run(args):
    data = store.load()
    if args.cmd in ("list", "mailing"):
        for line in lists.listing(data, args.all) if args.cmd == "list" else lists.mailing(data):
            print(line)
        return
    if args.cmd == "export":
        lists.export(data, args.file)
        return
    if args.cmd == "add":
        print(f"added {members.add(data, args.name, args.email, args.phone, args.born)['no']}")
    elif args.cmd == "leave":
        members.leave(data, args.no)
    else:
        members.set_newsletter(data, args.no, args.choice)
    store.save(data)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except store.ClubError as error:
        print(f"clubroll: {error}", file=sys.stderr)
        return 1
    return 0
