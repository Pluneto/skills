from dataclasses import dataclass, field
from datetime import date, datetime
from itertools import combinations

from yard.clock import as_datetime, at, is_open
from yard.jobfile import Work, YardError

FARTHEST = 24 * 366 * 5


@dataclass(frozen=True)
class Planned:
    job: object
    people: tuple
    moments: tuple

    @property
    def who(self):
        return ", ".join(person.name for person in self.people)

    @property
    def first(self):
        return self.moments[0]

    @property
    def last(self):
        return self.moments[-1] + 1

    @property
    def dry(self):
        return self.last + self.job.dry

    @property
    def start(self):
        return as_datetime(self.first)

    @property
    def end(self):
        return as_datetime(self.last)


@dataclass
class Plan:
    work: Work
    begins: date
    jobs: dict = field(default_factory=dict)

    @property
    def first(self):
        return at(self.begins.date(), self.begins.hour) if isinstance(self.begins, datetime) else at(self.begins)

    def busy(self, person):
        return {moment for planned in self.jobs.values() if person in planned.people for moment in planned.moments}


def in_order(jobs):
    return sorted(jobs, key=lambda job: (job.rank, job.due is None, job.due or date.max, job.id))


class Room:
    def __init__(self, plan, job):
        self.job, self.size = job, plan.work.places.get(job.place)
        self.taken = [(p.first, p.last, p.job.boat) for p in plan.jobs.values() if job.place and p.job.place == job.place]

    def full(self, moment):
        boats = {boat for first, last, boat in self.taken if first <= moment < last and boat != self.job.boat}
        return bool(self.job.place) and len(boats) >= self.size


def fit(plan, job, group, ready, room):
    busy, found = set().union(*map(plan.busy, group)), []
    for moment in range(ready, ready + FARTHEST):
        there = is_open(plan.work, moment) and not any(person.is_away(moment) for person in group)
        if job.fixed is not None and not found and not (there and moment == job.fixed):
            return None
        if not there and not found:
            continue
        if room.full(moment) or there and moment in busy:
            if job.fixed is not None:
                return None
            found = []
        elif there:
            found.append(moment)
            if len(found) == job.hours:
                return tuple(found)
    return None


def place(plan, job, ready):
    able = [(number, person) for number, person in enumerate(plan.work.crew) if job.skill in person.skills]
    options, room = [], Room(plan, job)
    for group in combinations(able, job.people):
        numbers, people = zip(*group)
        if set(job.who) <= {person.name for person in people}:
            moments = fit(plan, job, people, ready, room)
            if moments:
                options.append((moments[-1], numbers, Planned(job, people, moments)))
    if options:
        plan.jobs[job.id] = min(options, key=lambda option: option[:2])[2]
    return bool(options)


def make_plan(work, begins):
    plan = Plan(work, begins)
    done = {job.id for job in work.jobs if job.done}
    waiting = in_order(job for job in work.jobs if not job.done)
    fixed = [job for job in waiting if job.fixed is not None]
    wrong = [job for job in fixed if job.fixed < plan.first or not place(plan, job, job.fixed)]
    if wrong:
        raise YardError([f"job {job.id}: can't start at its fixed hour" for job in wrong])
    waiting = [job for job in waiting if job.fixed is None]
    while waiting:
        job = next(job for job in waiting if all(name in plan.jobs or name in done for name in job.after))
        waiting.remove(job)
        ready = max([plan.first, *(plan.jobs[name].dry for name in job.after if name not in done)])
        if not place(plan, job, ready):
            raise YardError([f"job {job.id}: there is no room for this in five years"])
    wrong = [f"job {job.id}: {name} isn't over and dry when this has to start" for job in fixed for name in job.after
             if name not in done and plan.jobs[name].dry > job.fixed]
    if wrong:
        raise YardError(wrong)
    return plan
