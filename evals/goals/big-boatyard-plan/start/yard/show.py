import json
from datetime import timedelta

from yard.clock import at, day_of, is_open, show_day, stretches


def plan_lines(plan):
    crew = {person.name: number for number, person in enumerate(plan.work.crew)}
    rows = [(first, crew[planned.who], last, planned) for planned in plan.jobs.values() for first, last in stretches(planned.moments)]
    return [f"{show_day(day_of(first))}  {first % 24:02}-{(last - 1) % 24 + 1:02}  {planned.who}  {planned.job.id}  "
            f"{planned.job.title} ({planned.job.boat})" for first, _, last, planned in sorted(rows, key=lambda row: row[:2])]


def plan_json(plan):
    jobs = [{"id": planned.job.id, "who": planned.who,
             "parts": [{"day": day_of(first).isoformat(), "from": first % 24, "to": (last - 1) % 24 + 1}
                       for first, last in stretches(planned.moments)]} for planned in plan.jobs.values()]
    return json.dumps({"from": plan.begins.isoformat(), "jobs": jobs}, ensure_ascii=False)


def late_jobs(plan):
    late = [planned for planned in plan.jobs.values() if planned.job.due and day_of(planned.last - 1) > planned.job.due]
    return sorted(late, key=lambda planned: (planned.last, planned.job.id))


def late_lines(plan):
    return [f"{p.job.id}: due {show_day(p.job.due)}, ends {show_day(day_of(p.last - 1))}" for p in late_jobs(plan)]


def load_lines(plan, weeks):
    monday, lines = plan.begins - timedelta(days=plan.begins.weekday()), []
    for week in range(weeks):
        first = monday + timedelta(weeks=week)
        span = range(at(first), at(first + timedelta(weeks=1)))
        for person in plan.work.crew:
            there = sum(is_open(plan.work, moment) for moment in span)
            busy = sum(moment in span for moment in plan.busy(person))
            lines.append(f"{person.name}  week {first.isocalendar().week}  {busy} of {there}")
    return lines
