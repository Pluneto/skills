import argparse
import shlex
import sys
from pathlib import Path

from . import hours, jobs, locks, people, report, stamps, store
from .errors import ShopError
from .forms import columns, parse_day, parse_money, parse_month, parse_time, show_money, show_time


def parser():
    ap = argparse.ArgumentParser(prog="shoptime")
    sub = ap.add_subparsers(dest="cmd", required=True)

    person = sub.add_parser("person").add_subparsers(dest="action", required=True)
    add = person.add_parser("add")
    add.add_argument("name")
    add.add_argument("--rate", required=True)
    add.add_argument("--badge")
    rate = person.add_parser("rate")
    rate.add_argument("name")
    rate.add_argument("rate")
    rate.add_argument("--from", dest="start", required=True)
    badge = person.add_parser("badge")
    badge.add_argument("name")
    badge.add_argument("badge")
    rename = person.add_parser("rename")
    rename.add_argument("name")
    rename.add_argument("new")
    person.add_parser("list")

    job = sub.add_parser("job").add_subparsers(dest="action", required=True)
    for action in ("add", "change"):
        cmd = job.add_parser(action)
        cmd.add_argument("code")
        if action == "add":
            cmd.add_argument("title")
            cmd.add_argument("--internal", action="store_true")
        else:
            cmd.add_argument("--title")
        for name in ("customer", "budget", "rate"):
            cmd.add_argument("--" + name)
    close = job.add_parser("close")
    close.add_argument("code")
    close.add_argument("--on")
    job.add_parser("list")

    log = sub.add_parser("log")
    for name in ("who", "job", "day", "time"):
        log.add_argument(name)
    log.add_argument("--note", default="")
    fix = sub.add_parser("fix")
    fix.add_argument("id", type=int)
    for name in ("who", "job", "day", "time", "note"):
        fix.add_argument("--" + name)
    sub.add_parser("drop").add_argument("id", type=int)
    show = sub.add_parser("hours")
    for name in ("month", "job", "who"):
        show.add_argument("--" + name)

    load = sub.add_parser("import")
    load.add_argument("file")
    load.add_argument("--dry-run", action="store_true")
    month = sub.add_parser("report")
    month.add_argument("month")
    month.add_argument("--csv")
    for name in ("lock", "unlock"):
        sub.add_parser(name).add_argument("month")
    sub.add_parser("months")
    return ap


def person_command(args):
    everybody = people.load()
    if args.action == "list":
        for person in people.in_order(everybody):
            rate = people.rate_on(person, store.today().isoformat())
            print(columns(person["name"], person["badge"], show_money(rate)))
        return False
    if args.action == "add":
        people.add(everybody, args.name, parse_money(args.rate), args.badge)
    else:
        person = people.find(everybody, args.name)
        if args.action == "rate":
            people.set_rate(person, parse_money(args.rate), parse_day(args.start))
        elif args.action == "badge":
            people.check_new([p for p in everybody if p is not person], badge=args.badge)
            person["badge"] = args.badge
        else:
            people.check_new([p for p in everybody if p is not person], args.new)
            entries = hours.load()
            hours.rename(entries, person["name"], args.new)
            hours.save(entries)
            person["name"] = args.new
    people.save(everybody)
    return True


def job_command(args):
    all_jobs = jobs.load()
    if args.action == "list":
        for code in jobs.in_order(all_jobs):
            job = all_jobs[code]
            budget = show_time(job["budget"]) if job["budget"] is not None else ""
            closed = f"closed {job['closed']}" if job["closed"] else ""
            print(columns(f"{code} {job['title']}", job["customer"] or "internal", budget, closed))
        return False
    budget = parse_time(args.budget) if getattr(args, "budget", None) else None
    rate = parse_money(args.rate) if getattr(args, "rate", None) else None
    if args.action == "add":
        jobs.add(all_jobs, args.code, args.title, args.customer, budget, rate, args.internal)
    else:
        job = all_jobs[jobs.code_of(all_jobs, args.code)]
        if args.action == "close":
            job["closed"] = (parse_day(args.on) if args.on else store.today()).isoformat()
        else:
            if args.customer and job.get("internal"):
                raise ShopError("an internal job has no customer")
            new = {"title": args.title, "customer": args.customer, "budget": budget, "rate": rate}
            job.update({key: value for key, value in new.items() if value is not None})
    jobs.save(all_jobs)
    return True


def log(args):
    entries = hours.load()
    entry = {"who": args.who, "job": args.job, "day": parse_day(args.day).isoformat(), "minutes": parse_time(args.time),
             "note": args.note}
    hours.check(entry, people.load(), jobs.load())
    locks.check(entry["day"])
    entries.append({"id": hours.next_id(entries), **entry})
    hours.keep_next_id(entries[-1]["id"] + 1)
    hours.save(entries)
    print(f"entry {entries[-1]['id']}")
    return True


def fix(args):
    entries = hours.load()
    entry = hours.find(entries, args.id)
    new = {"who": args.who, "job": args.job, "note": args.note,
           "day": parse_day(args.day).isoformat() if args.day else None,
           "minutes": parse_time(args.time) if args.time else None}
    changed = hours.check({**entry, **{key: value for key, value in new.items() if value is not None}},
                          people.load(), jobs.load())
    if changed == entry:
        return False
    locks.check(entry["day"], changed["day"])
    entry.update(changed)
    hours.save(entries)
    return True


def drop(args):
    entries = hours.load()
    entry = hours.find(entries, args.id)
    locks.check(entry["day"])
    hours.keep_next_id(hours.next_id(entries))
    entries.remove(entry)
    hours.save(entries)
    return True


def show_hours(args):
    month = parse_month(args.month) if args.month else None
    total = 0
    for entry in hours.chosen(hours.load(), month, args.job, args.who):
        total += entry["minutes"]
        print(columns(entry["id"], entry["day"], entry["who"], entry["job"], show_time(entry["minutes"]), entry["note"]))
    print(columns("total", show_time(total)))
    return False


def import_stamps(args):
    counts = stamps.load(args.file, args.dry_run)
    print(", ".join(f"{name} {count}" for name, count in counts.items()))
    args.exit_code = 3 if counts["rejected"] else 0
    return counts["imported"] > 0 and not args.dry_run


def show_report(args):
    made = locks.current(parse_month(args.month))
    for line in report.text(made):
        print(line)
    if args.csv:
        store.replace(Path(args.csv), report.sheet(made))
    return False


def lock(args):
    (locks.lock if args.cmd == "lock" else locks.unlock)(parse_month(args.month))
    return True


def show_months(args):
    for month, locked in locks.months(hours.load()):
        print(columns(month, "locked" if locked else "open"))
    return False


COMMANDS = {"person": person_command, "job": job_command, "log": log, "fix": fix, "drop": drop, "hours": show_hours,
            "import": import_stamps, "report": show_report, "lock": lock, "unlock": lock, "months": show_months}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    args = parser().parse_args(argv)
    try:
        if COMMANDS[args.cmd](args):
            store.add_to_journal(shlex.join(argv))
    except ShopError as error:
        print(f"shoptime: {error}", file=sys.stderr)
        return 1
    return getattr(args, "exit_code", 0)
