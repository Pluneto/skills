import csv
import io

COLUMNS = ("id", "name", "type", "sow", "packets", "added", "notes")


def safe(value):
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def to_csv(seeds):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    writer.writerows([safe(getattr(seed, column)) for column in COLUMNS] for seed in seeds)
    return out.getvalue()
