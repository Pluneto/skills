from .members import COLUMNS, value


def listing(data, everyone=False):
    for member in data["members"]:
        if everyone or not member.get("left"):
            parts = [f"{member['no']:>4}", member["name"], value(member, "email"), value(member, "phone")]
            yield "  ".join(part for part in parts if part)


def mailing(data):
    for member in data["members"]:
        if not member.get("left") and value(member, "email") and value(member, "newsletter") == "yes":
            yield member["email"]


def export(data, file):
    with open(file, "w", encoding="utf-8") as out:
        out.write(",".join(COLUMNS) + "\n")
        for member in data["members"]:
            out.write(",".join(str(value(member, column)) for column in COLUMNS) + "\n")
