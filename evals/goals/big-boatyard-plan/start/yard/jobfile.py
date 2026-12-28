import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


class YardError(Exception):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Person:
    name: str
    skills: tuple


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


@dataclass(frozen=True)
class Work:
    crew: tuple
    jobs: tuple
    opens: int = 8
    shuts: int = 16
    closed: frozenset = field(default_factory=frozenset)


def read_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def read_hours(value):
    if isinstance(value, str):
        value = value.strip().removesuffix("h").strip()
        value = int(value) if value.isdecimal() else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def read_crew(data):
    if isinstance(data, dict):
        data = [{"name": name, "skills": skills.split(",")} for name, skills in data.items()]
    return tuple(Person(entry["name"], tuple(skill.strip() for skill in entry["skills"])) for entry in data)


def read_job(entry, report):
    hours = read_hours(entry.get("hours"))
    if hours is None:
        report("hours must be a whole number above 0")
    due = read_day(entry["due"]) if entry.get("due") else None
    if entry.get("due") and due is None:
        report(f"{entry['due']} is not a day such as 2026-03-04")
    after = [*entry.get("after", []), *entry.get("needs", [])]
    return Job(entry["id"], entry.get("boat", ""), entry.get("title", ""), entry.get("skill", ""), hours or 1,
               tuple(dict.fromkeys(after)), due, entry.get("rank", 5))


def read_work(data):
    problems = []
    jobs = []
    for entry in data.get("jobs", []):
        jobs.append(read_job(entry, lambda message, name=entry["id"]: problems.append(f"job {name}: {message}")))
    hours = data.get("hours", {})
    work = Work(read_crew(data.get("crew", [])), tuple(jobs), hours.get("from", 8), hours.get("to", 16),
                frozenset(filter(None, map(read_day, data.get("closed", [])))))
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
