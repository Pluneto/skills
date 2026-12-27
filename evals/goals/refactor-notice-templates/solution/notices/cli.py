import argparse
import csv
import json
import sys
from pathlib import Path

from .check import TemplateError
from .render import render_all


def rows_of(path):
    if path.lower().endswith(".json"):
        yield from json.loads(Path(path).read_text(encoding="utf-8-sig"), parse_float=str, parse_int=str)
        return
    with open(path, encoding="utf-8-sig", newline="") as file:
        yield from csv.DictReader(file)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="notices")
    ap.add_argument("template")
    ap.add_argument("data")
    ap.add_argument("folder")
    args = ap.parse_args(argv)
    count = code = 0
    try:
        with open(args.template, encoding="utf-8", newline="") as file:
            template = file.read()
        for count, notice in enumerate(render_all(template, rows_of(args.data)), 1):
            path = Path(args.folder) / f"{count:04}.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as file:
                file.write(notice.text)
            for name in notice.missing:
                print(f"{count:04}: no field '{name}'", file=sys.stderr)
                code = 1
    except (OSError, json.JSONDecodeError, TemplateError) as problem:
        print(problem, file=sys.stderr)
        return 2
    print(f"{count} notice{'' if count == 1 else 's'}")
    return code
