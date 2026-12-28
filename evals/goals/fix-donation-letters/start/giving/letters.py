from decimal import Decimal

from .ledger import gifts_of


def money(amount):
    return f"EUR {amount:,.2f}"


def letter(data, donor, year):
    gifts = gifts_of(data, donor, year)
    amounts = [Decimal(g["amount"]) for g in gifts]
    count = sum(a > 0 for a in amounts)
    lines = [f"Dear {donor['name']},", "",
             f"in {year} you gave {money(sum(amounts))} in {count} gift{'' if count == 1 else 's'}:", ""]
    lines += [f"  {g['date']}  {money(a)}" for g, a in zip(gifts, amounts)]
    return "\n".join([*lines, "", "Thank you!"])


def summary(data, year):
    total, donors = Decimal(0), 0
    for donor in data["donors"]:
        amounts = [Decimal(g["amount"]) for g in gifts_of(data, donor, year)]
        total += sum(amounts)
        donors += any(a > 0 for a in amounts)
    return f"{year}: {money(total)} from {donors} donor{'' if donors == 1 else 's'}"
