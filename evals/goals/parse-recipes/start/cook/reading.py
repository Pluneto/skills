import re

from cook.amounts import read, show


def plain(match):
    amount, rest = read(match[1].strip())
    return show(amount) if amount and not rest else match[0]


def card(recipe):
    lines = [recipe.facts.get("title", "Recipe")]
    serves = recipe.facts.get("serves") or recipe.facts.get("for")
    if serves:
        lines.append(f"for {serves}")
    lines.append("")
    for item in recipe.ingredients:
        amount = show(item.amount) + " " if item.amount else ""
        lines.append(f"* {amount}{item.name.removeprefix('@')}{f' ({item.note})' if item.note else ''}")
    method = "\n".join(re.sub(r"\{([^{}]*)\}", plain, line) for line in recipe.method).strip("\n")
    return "\n".join([*lines, *(["", method] if method else [])])
