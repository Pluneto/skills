import argparse
import sys
from datetime import datetime, timezone

from .count import count, count_by_day
from .read import all_lines


def report(numbers, top):
    yield f"requests        {numbers['requests']}"
    yield f"page views      {numbers['views']}"
    yield f"visitors        {numbers['visitors']}"
    yield f"visits          {numbers['visits']}"
    yield f"bytes           {numbers['bytes']}"
    yield f"median time     {numbers['median']} ms"
    yield f"slowest 5%      {numbers['slowest']} ms"
    yield f"errors          {numbers['errors']:.1f}%"
    if numbers["unreadable"]:
        yield f"unreadable lines  {numbers['unreadable']}"
    if numbers["pages"] and top:
        yield ""
        yield "top pages"
        for page, views in numbers["pages"][:top]:
            yield f"{views:6}  {page}"


def daily(lines, site, top):
    days, unreadable = count_by_day(lines, site)
    parts = [[f"== {datetime.fromtimestamp(start, timezone.utc):%Y-%m-%d} ==", *report(numbers, top)] for start, numbers in days]
    if unreadable:
        parts.append([f"unreadable lines  {unreadable}"])
    for place, part in enumerate(parts):
        yield from ["", *part] if place else part


def main(argv=None):
    ap = argparse.ArgumentParser(prog="accessreport")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--site", default="")
    ap.add_argument("--by", choices=("day",))
    args = ap.parse_args(argv)
    try:
        lines = all_lines(args.files)
        if args.by:
            page = list(daily(lines, args.site, args.top))
        else:
            page = list(report(count(lines, args.site), args.top))
    except OSError as problem:
        print(problem, file=sys.stderr)
        return 2
    for line in page:
        print(line)
    return 0
