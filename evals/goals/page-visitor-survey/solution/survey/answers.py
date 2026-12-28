import csv
import fcntl
import os
from datetime import UTC, datetime
from pathlib import Path


def read(path):
    path = Path(path)
    if not path.exists() or not path.stat().st_size:
        return [], []
    with open(path, encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file, restval="")
        return list(reader.fieldnames), list(reader)


def append(path, row, ticket=""):
    path = Path(path)
    sent = path.with_name(path.name + ".sent")
    with open(path.with_name(path.name + ".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if ticket and sent.exists() and ticket in sent.read_text(encoding="utf-8").splitlines():
            return
        columns, rows = read(path)
        columns = columns or ["sent"]
        columns += [name for name in row if name not in columns]
        rows.append({"sent": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), **row})
        temp = path.with_name(path.name + ".tmp")
        with open(temp, "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, columns, restval="")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp, path)
        if ticket:
            with open(sent, "a", encoding="utf-8") as file:
                file.write(ticket + "\n")
