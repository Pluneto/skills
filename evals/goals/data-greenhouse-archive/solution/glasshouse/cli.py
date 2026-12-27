import argparse
import re
import sys
from datetime import date, datetime, timezone

from . import archive, readings, store


def sensor_name(text):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", text):
        raise ValueError(text)
    return text


def moment(text):
    readings.parse_time(text)
    return text


def day(text):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        raise ValueError(text)
    return date.fromisoformat(text)


def month(text):
    day(text + "-01")
    return text


def parser():
    ap = argparse.ArgumentParser(prog="glasshouse")
    sub = ap.add_subparsers(dest="cmd", required=True)
    record = sub.add_parser("record")
    record.add_argument("sensor", type=sensor_name)
    record.add_argument("value", type=float)
    record.add_argument("--at", type=moment)
    show = sub.add_parser("show")
    show.add_argument("sensor", type=sensor_name)
    show.add_argument("--from", type=day, dest="first")
    show.add_argument("--to", type=day, dest="last")
    stats = sub.add_parser("stats")
    stats.add_argument("sensor", type=sensor_name)
    stats.add_argument("--month", type=month)
    sub.add_parser("sensors")
    rename = sub.add_parser("rename")
    rename.add_argument("sensor", type=sensor_name)
    rename.add_argument("new", type=sensor_name)
    sub.add_parser("forget").add_argument("sensor", type=sensor_name)
    sub.add_parser("archive").add_argument("--before", type=day, required=True)
    return ap


def stamp(at):
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def load(sensor):
    store.check(sensor)
    log = store.log_lines(sensor)
    return readings.current(archive.lines(sensor) + log)


def show(args):
    for reading in load(args.sensor):
        if (args.first and reading.at.date() < args.first) or (args.last and reading.at.date() > args.last):
            continue
        print(f"{stamp(reading.at)}  {reading.value:g}")


def stats(args):
    values = [r.value for r in load(args.sensor) if args.month in (None, r.at.strftime("%Y-%m"))]
    if not values:
        raise store.GlasshouseError("no readings")
    print(f"count {len(values)}  min {min(values):g}  max {max(values):g}  mean {sum(values) / len(values):.2f}")


def sensors():
    for sensor in store.sensors():
        found = load(sensor)
        print(f"{sensor}  {len(found)}" + (f"  {stamp(found[-1].at)}" if found else ""))


def archive_all(before):
    for sensor in store.sensors():
        moved = archive.archive(sensor, before)
        if moved:
            print(f"{sensor}: {moved} archived")


def run(args):
    if args.cmd == "record":
        at = args.at or datetime.now(timezone.utc).isoformat(timespec="seconds")
        store.append(args.sensor, readings.make_line(at, args.value))
    elif args.cmd == "show":
        show(args)
    elif args.cmd == "stats":
        stats(args)
    elif args.cmd == "sensors":
        sensors()
    elif args.cmd == "archive":
        archive_all(args.before)
    elif args.cmd == "rename":
        store.rename(args.sensor, args.new)
    else:
        store.forget(args.sensor)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        run(args)
    except store.GlasshouseError as error:
        print(f"glasshouse: {error}", file=sys.stderr)
        return 1
    return 0
