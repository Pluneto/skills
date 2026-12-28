import csv
import io
from datetime import datetime, timedelta
from pathlib import Path

from . import hours, jobs, locks, people, store
from .errors import ShopError

HEADING = ["badge", "job", "in", "out", "break"]


class Rejected(Exception):
    pass


def read(file):
    try:
        text = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ShopError(f"cannot read {file}: {error}")
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=";"))
    if not rows or rows[0] != HEADING:
        raise ShopError(f"{file} does not start with {';'.join(HEADING)}")
    return [row for row in rows[1:] if row]


def moment(text):
    try:
        return datetime.strptime(text, "%d.%m.%Y %H:%M")
    except ValueError:
        raise Rejected("bad time")


def parts(start, end, pause):
    midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())
    spans = [(start, min(end, midnight)), (midnight, end)] if end > midnight else [(start, end)]
    lengths = [int((last - first).total_seconds()) // 60 for first, last in spans]
    longest = lengths.index(max(lengths))
    if pause and not (pause.isascii() and pause.isdigit()) or int(pause or 0) >= lengths[longest]:
        raise Rejected("bad break")
    lengths[longest] -= int(pause or 0)
    if sum(lengths) > hours.LONGEST:
        raise Rejected("too long")
    return [(first.date().isoformat(), length) for (first, _), length in zip(spans, lengths)]


def entries_of(row, everybody, all_jobs, locked):
    badge, code, start, end, pause = (*row, *[""] * 5)[:5]
    person = people.by_badge(everybody, badge)
    if person is None:
        raise Rejected("unknown badge")
    try:
        code = jobs.code_of(all_jobs, code)
    except ShopError:
        raise Rejected("unknown job")
    start, end = moment(start), moment(end)
    if end <= start:
        raise Rejected("bad time")
    made = parts(start, end, pause)
    days = [day for day, _ in made]
    if max(days) > store.today().isoformat():
        raise Rejected("future")
    if not all(jobs.takes_hours_on(all_jobs[code], day) for day in days):
        raise Rejected("job closed")
    if any(day[:7] in locked for day in days):
        raise Rejected("month locked")
    return [{"who": person["name"], "job": code, "day": day, "minutes": hours.rounded(minutes), "note": "clock"}
            for day, minutes in made]


def load(file, dry_run):
    rows = read(file)
    everybody, all_jobs, locked, entries = people.load(), jobs.load(), locks.load(), hours.load()
    stamps = store.read_json("stamps.json", [])
    seen = {tuple(stamp) for stamp in stamps}
    counts = {"imported": 0, "known": 0, "rejected": 0}
    rejected = []
    number = hours.next_id(entries)
    for row in rows:
        stamp = tuple((*row, "", "", "")[:3:2])
        if stamp in seen:
            counts["known"] += 1
            continue
        try:
            for entry in entries_of(row, everybody, all_jobs, locked):
                entries.append({"id": number, **entry})
                number += 1
            counts["imported"] += 1
            seen.add(stamp)
            stamps.append(stamp)
        except Rejected as reason:
            counts["rejected"] += 1
            rejected.append([*row, str(reason)])
    if not dry_run:
        write_rejected(Path(f"{file}.rejected"), rejected)
        if counts["imported"]:
            hours.keep_next_id(number)
            store.write_json("stamps.json", stamps)
            hours.save(entries)
    return counts


def write_rejected(path, rows):
    if not rows:
        path.unlink(missing_ok=True)
        return
    out = io.StringIO()
    csv.writer(out, delimiter=";", lineterminator="\n").writerows([[*HEADING, "reason"], *rows])
    store.replace(path, out.getvalue())
