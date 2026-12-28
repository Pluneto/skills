import argparse
import sys

from folio import html, lists, plain
from folio.document import open_document
from folio.reader import FolioError


def main():
    ap = argparse.ArgumentParser(prog="folio")
    ap.add_argument("command", choices=("html", "text", "check", "outline", "links"))
    ap.add_argument("file")
    args = ap.parse_args()
    try:
        document = open_document(args.file)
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
