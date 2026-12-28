from .money import show_amount


def in_month(entry, month):
    return month is None or entry["date"].startswith(month + "-")


def listing(data, month=None):
    rows = sorted((e for e in data["entries"] if in_month(e, month)), key=lambda e: (e["date"], e["id"]))
    for e in rows:
        yield f"{e['id']:>4}  {e['date']}  {show_amount(e['cents']):>10}  {e['category']}  {e.get('note', '')}".rstrip()


def report(data, month=None):
    totals = {}
    for e in data["entries"]:
        if in_month(e, month):
            totals[e["category"]] = totals.get(e["category"], 0) + e["cents"]
    for category in sorted(totals):
        line = f"{category}: {show_amount(totals[category])}"
        if month and category in data["budgets"]:
            line += f" of {show_amount(data['budgets'][category])}"
        yield line
