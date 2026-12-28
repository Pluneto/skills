import csv
import io
from decimal import Decimal

from .fees import days_of, fee_now
from .parcels import state_of


def report(store, month):
    rows = [p for p in store.parcels if state_of(p) == "collected" and p["closed"].startswith(month)]
    rows.sort(key=lambda p: (p["closed"], p["id"]))
    out, total = io.StringIO(), Decimal(0)
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["id", "collected", "days", "fee"])
    for parcel in rows:
        fee = fee_now(parcel)
        total += fee
        writer.writerow([parcel["id"], parcel["closed"][:10], days_of(parcel), f"{fee:.2f}"])
    writer.writerow(["total", "", "", f"{total:.2f}"])
    return out.getvalue()
