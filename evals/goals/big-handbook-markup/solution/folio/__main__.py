import argparse
import re
import sys

from folio import html, lists, plain
from folio.document import open_document
from folio.flow import FolioError


def setting(text):
    match = re.fullmatch(r"([a-z][a-z0-9-]*)(?:=(.*))?", text)
    if not match:
        raise argparse.ArgumentTypeError(f"{text} is not a value such as board or season=2027")
    return match[1], match[2] or ""


def main():
    ap = argparse.ArgumentParser(prog="folio")
    ap.add_argument("command", choices=("html", "text", "check", "outline", "links"))
    ap.add_argument("file")
    ap.add_argument("--set", action="append", type=setting, default=[], metavar="NAME[=VALUE]", help="set a value, whatever the files say")
    args = ap.parse_args()
    try:
        document = open_document(args.file, dict(args.set))
    except FolioError as error:
        print(f"folio: {error}", file=sys.stderr)
        return 1
    if args.command == "check" or document.problems:
        out = sys.stdout if args.command == "check" else sys.stderr
        for problem in document.problems:
            print(problem, file=out)
        return 1 if document.problems else 0
    if args.command in ("html", "text"):
        text = (html if args.command == "html" else plain).render(document)
    else:
        text = "".join(f"{line}\n" for line in getattr(lists, args.command)(document))
    sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


sys.exit(main())
