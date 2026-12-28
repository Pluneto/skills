from dataclasses import dataclass, field
from datetime import date

from yard.clock import as_datetime, at, is_open
from yard.jobfile import Work, YardError

FARTHEST = 24 * 366 * 5


@dataclass(frozen=True)
class Planned:
    job: object
    person: object
    moments: tuple

    @property
    def who(self):
        return self.person.name

    @property
    def first(self):
        return self.moments[0]

    @property
    def last(self):
        return self.moments[-1] + 1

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

    def busy(self, person):
        return {moment for planned in self.jobs.values() if planned.person == person for moment in planned.moments}


def in_order(jobs):
    return sorted(jobs, key=lambda job: (job.rank, job.due is None, job.due or date.max, job.id))


def fit(plan, job, person, ready):
    busy, found = plan.busy(person), []
    for moment in range(ready, ready + FARTHEST):
        if not is_open(plan.work, moment):
            continue
        if moment in busy:
            found = []
            continue
        found.append(moment)
        if len(found) == job.hours:
            return tuple(found)
    return None


def place(plan, job):
    ready = max([at(plan.begins), *(plan.jobs[name].last for name in job.after)])
    options = []
    for number, person in enumerate(plan.work.crew):
        if job.skill in person.skills:
            moments = fit(plan, job, person, ready)
            if moments:
                options.append((moments[-1], number, Planned(job, person, moments)))
    if not options:
        raise YardError([f"job {job.id}: there is no room for this in five years"])
    plan.jobs[job.id] = min(options, key=lambda option: option[:2])[2]


def make_plan(work, begins):
    plan, waiting = Plan(work, begins), in_order(work.jobs)
    while waiting:
        job = next(job for job in waiting if all(name in plan.jobs for name in job.after))
        waiting.remove(job)
        place(plan, job)
    return plan
