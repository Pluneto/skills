import argparse
import re

from desk.store import Store


def month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise argparse.ArgumentTypeError(f"{text} is not a month such as 2026-03")
    return text


def report(items, wanted):
    found = [item for item in items if item["found"].startswith(wanted)]
    lines = [f"found: {len(found)}"]
    for state in ("here", "returned", "charity"):
        lines.append(f"  {state}: {sum(item['state'] == state for item in found)}")
    return lines


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="desk.report")
    ap.add_argument("--data", default="data")
    ap.add_argument("month", type=month)
    args = ap.parse_args()
    print("\n".join(report(Store(args.data).items(), args.month)))
