import argparse
import sys

from .feed import read_points, read_stops
from .finder import StopFinder


def show(found):
    for stop in found:
        print(f"{stop.metres} m  {stop.id}  {stop.name}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="stops")
    ap.add_argument("feed")
    sub = ap.add_subparsers(dest="cmd", required=True)
    nearest = sub.add_parser("nearest")
    nearest.add_argument("lat", type=float)
    nearest.add_argument("lon", type=float)
    nearest.add_argument("--limit", type=int, default=5)
    nearest.add_argument("--mode")
    within = sub.add_parser("within")
    for name in ("lat", "lon", "metres"):
        within.add_argument(name, type=float)
    within.add_argument("--mode")
    sub.add_parser("batch").add_argument("points")
    args = ap.parse_args(argv)
    try:
        finder = StopFinder(read_stops(args.feed))
        if args.cmd == "nearest":
            show(finder.nearest(args.lat, args.lon, args.limit, args.mode))
        elif args.cmd == "within":
            show(finder.within(args.lat, args.lon, args.metres, args.mode))
        else:
            for lat, lon in read_points(args.points):
                show(finder.nearest(lat, lon))
                print()
    except (OSError, ValueError) as problem:
        print(problem, file=sys.stderr)
        return 2
    return 0
