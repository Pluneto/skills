import json
from datetime import datetime

from . import jobs, people, store
from .errors import ShopError
from .forms import round_half_up

STEP = 5
LONGEST = 16 * 60


def load():
    path = store.folder() / "hours.jsonl"
    entries = []
    if path.exists():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                entries.append(newer(json.loads(line), number))
    return entries


def newer(entry, number):
    if "date" in entry:
        entry["day"] = datetime.strptime(entry.pop("date"), "%d.%m.%Y").date().isoformat()
    if "hours" in entry:
        entry["minutes"] = round_half_up(str(entry.pop("hours") * 60))
    entry.setdefault("id", number)
    entry.setdefault("note", "")
    return entry


def save(entries):
    lines = [json.dumps(entry, ensure_ascii=False) + "\n" for entry in entries]
    store.replace(store.folder() / "hours.jsonl", "".join(lines))


def next_id(entries):
    path = store.folder() / "next.txt"
    known = int(path.read_text()) if path.exists() else 1
    return max([known, *(entry["id"] + 1 for entry in entries)])


def keep_next_id(number):
    store.replace(store.folder() / "next.txt", f"{number}\n")


def rounded(minutes):
    return -(-minutes // STEP) * STEP


def check(entry, everybody, all_jobs):
    entry["who"] = people.find(everybody, entry["who"])["name"]
    entry["job"] = jobs.code_of(all_jobs, entry["job"])
    entry["minutes"] = rounded(entry["minutes"])
    if not STEP <= entry["minutes"] <= LONGEST:
        raise ShopError("an entry has at least 0:05 and at most 16:00")
    if entry["day"] > store.today().isoformat():
        raise ShopError(f"{entry['day']} is in the future")
    if not jobs.takes_hours_on(all_jobs[entry["job"]], entry["day"]):
        raise ShopError(f"{entry['job']} was closed on {all_jobs[entry['job']]['closed']}")
    return entry


def find(entries, number):
    for entry in entries:
        if entry["id"] == number:
            return entry
    raise ShopError(f"there is no entry {number}")


def rename(entries, old, new):
    for entry in entries:
        if entry["who"].casefold() == old.casefold():
            entry["who"] = new


def chosen(entries, month=None, job=None, who=None):
    for entry in sorted(entries, key=lambda entry: (entry["day"], entry["id"])):
        if month and not entry["day"].startswith(month + "-"):
            continue
        if job and entry["job"].casefold() != job.casefold():
            continue
        if who and entry["who"].casefold() != who.casefold():
            continue
        yield entry
