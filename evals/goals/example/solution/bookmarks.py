import argparse
import html
import json
import os
from pathlib import Path

DB = Path(os.environ.get("BOOKMARKS_DB", "bookmarks.json"))


def load():
    return json.loads(DB.read_text()) if DB.exists() else []


def save(items):
    DB.write_text(json.dumps(items, indent=2))


def line(item):
    return f"{item['title']}  {item['url']}"


def search(items, words):
    words = [w.lower() for w in words]

    def rank(item):
        title = item["title"].lower()
        everything = " ".join([title, item["url"].lower(), item.get("note", "").lower()])
        if not all(w in everything for w in words):
            return None
        return -sum(w in title for w in words)
    ranked = [(rank(item), item) for item in items]
    return [item for score, item in sorted((r for r in ranked if r[0] is not None), key=lambda r: r[0])]


def export(items, path):
    rows = [f'    <DT><A HREF="{html.escape(i["url"])}">{html.escape(i["title"])}</A>' for i in items]
    Path(path).write_text("\n".join(["<!DOCTYPE NETSCAPE-Bookmark-file-1>",
                                     '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
                                     "<TITLE>Bookmarks</TITLE>", "<H1>Bookmarks</H1>", "<DL><p>", *rows, "</DL><p>", ""]),
                          encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bookmarks")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("url")
    add.add_argument("title")
    add.add_argument("--note", default="")
    sub.add_parser("list")
    sub.add_parser("search").add_argument("words", nargs="+")
    sub.add_parser("export").add_argument("file")
    args = ap.parse_args(argv)
    items = load()
    if args.cmd == "add":
        items.append({"url": args.url, "title": args.title, "note": args.note})
        save(items)
    elif args.cmd == "export":
        export(items, args.file)
    else:
        for item in search(items, args.words) if args.cmd == "search" else items:
            print(line(item))


if __name__ == "__main__":
    main()
