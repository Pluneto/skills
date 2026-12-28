import argparse
import sys

from .count import count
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


def main(argv=None):
    ap = argparse.ArgumentParser(prog="accessreport")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--site", default="")
    args = ap.parse_args(argv)
    try:
        lines = all_lines(args.files)
    except OSError as problem:
        print(problem, file=sys.stderr)
        return 2
    print("\n".join(report(count(lines, args.site), args.top)))
    return 0
