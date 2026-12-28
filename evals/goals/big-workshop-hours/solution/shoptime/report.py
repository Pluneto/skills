import csv
import io
from fractions import Fraction

from . import hours, jobs, people
from .forms import by_name, columns, show_money, show_time

HEADING = ["month", "customer", "job", "person", "hours", "amount"]


def make(month):
    everybody, all_jobs, entries = people.load(), jobs.load(), hours.load()
    groups = {}
    for code in jobs.in_order(all_jobs):
        job = all_jobs[code]
        lines = people_lines(everybody, job, [e for e in entries if e["job"] == code and e["day"][:7] == month])
        if lines:
            spent = sum(e["minutes"] for e in entries if e["job"] == code and e["day"][:7] <= month)
            customer = "" if job.get("internal") else job["customer"]
            groups.setdefault(customer, []).append({
                "code": code, "title": job["title"], "people": lines,
                "over": job["budget"] is not None and spent > job["budget"]})
    order = sorted((customer for customer in groups if customer), key=by_name) + [""] * ("" in groups)
    return {"month": month, "customers": [{"name": customer, "jobs": groups[customer]} for customer in order]}


def people_lines(everybody, job, entries):
    lines = []
    for person in people.in_order(everybody):
        own = [entry for entry in entries if entry["who"] == person["name"]]
        if own:
            worth = sum(entry["minutes"] * (job["rate"] if job["rate"] is not None else people.rate_on(person, entry["day"]))
                        for entry in own)
            cents = None if job.get("internal") else int(Fraction(worth, 60) + Fraction(1, 2))
            lines.append({"name": person["name"], "minutes": sum(entry["minutes"] for entry in own), "cents": cents})
    return lines


def added(lines):
    return sum(line["minutes"] for line in lines), sum(line["cents"] or 0 for line in lines)


def text(report):
    yield report["month"]
    everything = []
    for customer in report["customers"]:
        def row(name, lines, *more):
            minutes, cents = added(lines)
            return columns(name, show_time(minutes), show_money(cents) if customer["name"] else "-", *more)
        lines = [line for job in customer["jobs"] for line in job["people"]]
        everything += lines
        yield row(customer["name"] or "internal", lines)
        for job in customer["jobs"]:
            yield "  " + row(f"{job['code']} {job['title']}", job["people"], "over budget" if job["over"] else "")
            for line in job["people"]:
                yield "    " + row(line["name"], [line])
    minutes, cents = added(everything)
    yield columns("total", show_time(minutes), show_money(cents))


def sheet(report):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(HEADING)
    for customer in report["customers"]:
        for job in customer["jobs"]:
            for line in job["people"]:
                worked = show_money(int(Fraction(line["minutes"] * 100, 60) + Fraction(1, 2)))
                amount = "" if line["cents"] is None else show_money(line["cents"])
                writer.writerow([report["month"], customer["name"], job["code"], line["name"],
                                 worked.replace(".", ","), amount.replace(".", ",")])
    return out.getvalue()
