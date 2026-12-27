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
    values = {}
    for column in members.COLUMNS[1:]:
        cell = cells.get(column)
        if cell == CLEAR and column == "newsletter":
            values[column] = "no"
        elif cell:
            values[column] = members.clean(column, "" if cell == CLEAR else sheet.unprotected(cell))
    return values


def merge(member, values):
    changed = False
    for column, new in values.items():
        old = members.value(member, column)
        if (new or "") != old and not (column == "newsletter" and old == "refused"):
            member[column] = new
            changed = True
    return changed


def run(data, file):
    result = copy.deepcopy(data)
    counts = {"new": 0, "changed": 0, "unchanged": 0}
    seen, wrong = {}, {}
    for line, cells, too_many in sheet.read(file):
        try:
            if too_many:
                raise ClubError("more cells than columns")
            found = find(data, cells)
            values = new_values(cells)
            if found is None:
                if "name" not in values:
                    raise ClubError("a new member needs a name")
                member = {"no": result["next_no"], "name": "", "email": "", "phone": "", "born": None,
                          "joined": date.today().isoformat(), "left": None, "newsletter": "no", **values}
                result["next_no"] += 1
                result["members"].append(member)
                counts["new"] += 1
            else:
                member = members.get(result, found["no"])
                if member["no"] in seen:
                    raise ClubError(f"member {member['no']} is in line {seen[member['no']]} already")
                counts["changed" if merge(member, values) else "unchanged"] += 1
            seen[member["no"]] = line
        except ClubError as error:
            wrong[line] = str(error)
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
