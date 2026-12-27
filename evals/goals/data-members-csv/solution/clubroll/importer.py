import copy
from datetime import date

from . import members, sheet
from .store import ClubError

CLEAR = "-"


def find(data, cells):
    number = cells.get("no")
    if not number:
        return members.by_email(data, sheet.unprotected(cells.get("email", "")))
    if not (number.isascii() and number.isdigit()):
        raise ClubError(f"not a member number: {number}")
    return members.get(data, int(number))


def new_values(cells):
    values, mistakes = {}, []
    for column in members.COLUMNS[1:]:
        cell = cells.get(column)
        if cell == CLEAR and column == "newsletter":
            values[column] = "no"
        elif cell:
            try:
                values[column] = members.clean(column, "" if cell == CLEAR else sheet.unprotected(cell))
            except ClubError as error:
                mistakes.append(str(error))
    return values, mistakes


def merge(member, values):
    changed = False
    for column, new in values.items():
        old = members.value(member, column)
        if (new or "") != old.strip() and not (column == "newsletter" and old == "refused"):
            member[column] = new
            changed = True
    return changed


def add(result, values):
    member = {"no": result["next_no"], "name": "", "email": "", "phone": "", "born": None,
              "joined": date.today().isoformat(), "left": None, "newsletter": "no", **values}
    result["next_no"] += 1
    result["members"].append(member)
    return member


def run(data, file):
    result = copy.deepcopy(data)
    counts = {"new": 0, "changed": 0, "unchanged": 0}
    seen, wrong = {}, {}
    for line, cells, too_many in sheet.read(file):
        if too_many:
            wrong[line] = "more cells than columns"
            continue
        try:
            found = find(data, cells)
        except ClubError as error:
            wrong[line] = str(error)
            continue
        values, mistakes = new_values(cells)
        if found is None:
            if not cells.get("name"):
                mistakes.append("a new member needs a name")
            member = add(result, values)
            counts["new"] += 1
        else:
            member = members.get(result, found["no"])
            if member["no"] in seen:
                mistakes.append(f"member {member['no']} is in line {seen[member['no']]} already")
            else:
                counts["changed" if merge(member, values) else "unchanged"] += 1
        seen.setdefault(member["no"], line)
        if mistakes:
            wrong[line] = "; ".join(mistakes)
    owners = {}
    for member in result["members"]:
        email = members.value(member, "email").lower()
        if email:
            owners.setdefault(email, []).append(member["no"])
    for email, numbers in owners.items():
        lines = [seen[number] for number in numbers if number in seen]
        if len(numbers) > 1:
            for line in lines:
                wrong.setdefault(line, f"{email} would belong to more than one member")
    return result, counts, wrong
