import argparse
import sys

from . import bank, ledger, letters, store


def main(argv=None):
    ap = argparse.ArgumentParser(prog="giving")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("import").add_argument("file")
    letter = sub.add_parser("letter")
    letter.add_argument("who")
    letter.add_argument("year", type=int)
    sub.add_parser("summary").add_argument("year", type=int)
    sub.add_parser("donors")
    args = ap.parse_args(argv)
    data = store.load()
    if args.cmd == "import":
        try:
            rows, problems = bank.read(args.file)
        except (OSError, bank.BadFile) as problem:
            print(problem, file=sys.stderr)
            return 2
        added = ledger.add_rows(data, rows)
        store.save(data)
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"{added} new gift{'' if added == 1 else 's'}")
        return 1 if problems else 0
    if args.cmd == "letter":
        donor = ledger.find_donor(data, args.who)
        if donor is None:
            print(f"nobody called {args.who}", file=sys.stderr)
            return 2
        print(letters.letter(data, donor, args.year))
    elif args.cmd == "summary":
        print(letters.summary(data, args.year))
    else:
        for donor in data["donors"]:
            print(f"{donor['name']} <{donor['email']}>")
    return 0
