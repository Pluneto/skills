import argparse
import re

from desk.claims import OPEN
from desk.store import Store


def month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise argparse.ArgumentTypeError(f"{text} is not a month such as 2026-03")
    return text


def report(items, wanted, claims=()):
    found = [item for item in items if item["found"].startswith(wanted)]
    lines = [f"found: {len(found)}"]
    for state in ("here", "returned", "charity"):
        lines.append(f"  {state}: {sum(item['state'] == state for item in found)}")
    made = [claim for claim in claims if claim["made"].startswith(wanted)]
    lines.append(f"claims: {len(made)}")
    for name, states in (("open", OPEN), ("collected", ("collected",)), ("declined", ("declined",))):
        lines.append(f"  {name}: {sum(claim['state'] in states for claim in made)}")
    return lines


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="desk.report")
    ap.add_argument("--data", default="data")
    ap.add_argument("month", type=month)
    args = ap.parse_args()
    store = Store(args.data)
    print("\n".join(report(store.items(), args.month, store.claims())))
