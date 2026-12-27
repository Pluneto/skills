import csv
import io
from decimal import Decimal

from .clock import parse
from .fees import day_at_wall, days_of, fee_of
from .parcels import state_of


def report(store, month):
    rows = [(parse(p["closed"]), p["id"], p) for p in store.parcels if state_of(store, p) == "collected"]
    out, total = io.StringIO(), Decimal(0)
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["id", "collected", "days", "fee", "extended"])
    for closed, ident, parcel in sorted(rows, key=lambda row: row[:2]):
        day = day_at_wall(store, closed).isoformat()
        if day[:7] != month:
            continue
        fee = fee_of(store, parcel)
        total += fee
        writer.writerow([ident, day, days_of(store, parcel), f"{fee:.2f}", "yes" if parcel.get("extended") else "no"])
    writer.writerow(["total", "", "", f"{total:.2f}", ""])
    return out.getvalue()
