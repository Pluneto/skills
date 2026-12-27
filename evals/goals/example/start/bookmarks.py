import argparse
import json
import os
from pathlib import Path

DB = Path(os.environ.get("BOOKMARKS_DB", "bookmarks.json"))


def load():
    return json.loads(DB.read_text()) if DB.exists() else []


def save(items):
    DB.write_text(json.dumps(items, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bookmarks")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("url")
    add.add_argument("title")
    add.add_argument("--note", default="")
    sub.add_parser("list")
    args = ap.parse_args(argv)
    items = load()
    if args.cmd == "add":
        items.append({"url": args.url, "title": args.title, "note": args.note})
        save(items)
    else:
        for item in items:
            print(f"{item['title']}  {item['url']}")


if __name__ == "__main__":
    main()
