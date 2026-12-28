import argparse
import json
from collections import defaultdict
from pathlib import Path

from hall.rules import minutes

RATES = {"main": 1800, "lounge": 900, "kitchen": 1200}


def bill(records, month):
    owed = defaultdict(int)
    for record in records:
        if record.get("cancelled") or not record["date"].startswith(month + "-"):
            continue
        start, end = record["time"].split("-") if "time" in record else (record["start"], record["end"])
        owed[record["name"]] += RATES[record["room"]] * (minutes(end) - minutes(start)) // 60
    return owed


def main():
    ap = argparse.ArgumentParser(prog="hall.bill")
    ap.add_argument("--data", default="data")
    ap.add_argument("month", help="such as 2026-03")
    args = ap.parse_args()
    data = json.loads((Path(args.data) / "bookings.json").read_text(encoding="utf-8"))
    for name, cents in sorted(bill(data["bookings"], args.month).items()):
        print(f"{name}\t{cents / 100:.2f}")


if __name__ == "__main__":
    main()
