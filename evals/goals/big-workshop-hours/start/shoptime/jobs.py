from . import store
from .errors import ShopError
from .forms import by_name, round_half_up


def load():
    jobs = store.read_json("jobs.json", {})
    for job in jobs.values():
        if "budget_hours" in job:
            hours = job.pop("budget_hours")
            job["budget"] = None if hours is None else round_half_up(str(hours * 60))
        if job.get("customer") == "-":
            job.update(customer=None, internal=True)
        for key in ("customer", "budget", "rate", "closed"):
            job.setdefault(key, None)
    return jobs


def save(jobs):
    store.write_json("jobs.json", jobs)


def code_of(jobs, code):
    for known in jobs:
        if known.casefold() == code.casefold():
            return known
    raise ShopError(f"there is no job {code}")


def add(jobs, code, title, customer, budget, rate, internal):
    if any(known.casefold() == code.casefold() for known in jobs):
        raise ShopError(f"{code} is there already")
    if bool(customer) == internal:
        raise ShopError("a job has either a customer or is internal")
    jobs[code] = {"title": title, "customer": customer, "budget": budget, "rate": rate, "closed": None}
    if internal:
        jobs[code]["internal"] = True


def takes_hours_on(job, day):
    return not job["closed"] or day <= job["closed"]


def in_order(jobs):
    return sorted(jobs, key=by_name)
