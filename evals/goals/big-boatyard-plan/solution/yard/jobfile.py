import json
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from yard.clock import at


class YardError(Exception):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Person:
    name: str
    skills: tuple
    away: tuple = ()

    def is_away(self, moment):
        return any(first <= moment < last for first, last in self.away)


@dataclass(frozen=True)
class Job:
    id: str
    boat: str
    title: str
    skill: str
    hours: int
    after: tuple = ()
    due: date | None = None
    rank: int = 5
    people: int = 1
    who: tuple = ()
    place: str = ""
    dry: int = 0
    fixed: int | None = None
    done: bool = False


@dataclass(frozen=True)
class Work:
    crew: tuple
    jobs: tuple
    opens: int = 8
    shuts: int = 16
    closed: frozenset = field(default_factory=frozenset)
    places: dict = field(default_factory=dict, hash=False)


def read_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def read_moment(text):
    match = re.fullmatch(r"(\S+) ([01]?[0-9]|2[0-3])", text) if isinstance(text, str) else None
    day = read_day(match[1]) if match else None
    return at(day, int(match[2])) if day else None


def read_away(text):
    if not isinstance(text, str):
        return None
    if match := re.fullmatch(r"(\S+) ([0-9]{1,2})-([0-9]{1,2})", text):
        day, first, last = read_day(match[1]), int(match[2]), int(match[3])
        return (at(day, first), at(day, last)) if day and first < last <= 24 else None
    first, slash, last = text.partition("/")
    first, last = read_day(first), read_day(last if slash else first)
    return (at(first), at(last + timedelta(days=1))) if first and last and first <= last else None


def read_hours(value):
    if isinstance(value, str):
        value = value.strip().removesuffix("h").strip()
        value = int(value) if value.isdecimal() else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def read_person(entry, report):
    given = entry.get("away", [])
    away = [read_away(text) for text in given] if isinstance(given, list) else [None]
    if None in away:
        report("away must be a list of days such as 2026-03-04, 2026-03-10/2026-03-13 or 2026-03-05 08-12")
    return Person(entry["name"], tuple(skill.strip() for skill in entry["skills"]), tuple(filter(None, away)))


def read_crew(data, report):
    if isinstance(data, dict):
        data = [{"name": name, "skills": skills.split(",")} for name, skills in data.items()]
    return tuple(read_person(entry, lambda message, name=entry["name"]: report(f"person {name}: {message}")) for entry in data)


def read_job(entry, report):
    hours = read_hours(entry.get("hours"))
    if hours is None:
        report("hours must be a whole number above 0")
    due = read_day(entry["due"]) if entry.get("due") else None
    if entry.get("due") and due is None:
        report(f"{entry['due']} is not a day such as 2026-03-04")
    left = read_hours(entry["left"]) if "left" in entry else hours
    if left is None and hours or hours and left and left > hours:
        report("left must be a whole number above 0 and not more than hours")
    people = read_hours(entry.get("people", 1))
    if people is None:
        report("people must be a whole number above 0")
    dry = 0 if entry.get("dry", 0) in (0, "0", "0h") else read_hours(entry["dry"])
    if dry is None:
        report("dry must be a whole number of hours")
    fixed = read_moment(entry["fixed"]) if "fixed" in entry else None
    if "fixed" in entry and fixed is None:
        report("fixed must be a day and an hour such as 2026-03-05 10")
    who = entry.get("who", [])
    after = [*entry.get("after", []), *entry.get("needs", [])]
    return Job(entry["id"], entry.get("boat", ""), entry.get("title", ""), entry.get("skill", ""), left or 1,
               tuple(dict.fromkeys(after)), due, entry.get("rank", 5), people or 1, (who,) if isinstance(who, str) else tuple(who),
               entry.get("place", ""), dry or 0, fixed, entry.get("done") is True)


def read_work(data):
    problems = []
    jobs = []
    for entry in data.get("jobs", []):
        jobs.append(read_job(entry, lambda message, name=entry["id"]: problems.append(f"job {name}: {message}")))
    hours = data.get("hours", {})
    work = Work(read_crew(data.get("crew", []), problems.append), tuple(jobs), hours.get("from", 8), hours.get("to", 16),
                frozenset(filter(None, map(read_day, data.get("closed", [])))), data.get("places", {}))
    return work, problems


def load(path):
    from yard.check import problems
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise YardError([f"{path}: {getattr(error, 'strerror', None) or 'is not UTF-8'}"]) from None
    except json.JSONDecodeError as error:
        raise YardError([f"{path}: line {error.lineno}: {error.msg}"]) from None
    work, found = read_work(data)
    found += problems(work)
    if found:
        raise YardError([f"{path}: {problem}" for problem in found])
    return work
