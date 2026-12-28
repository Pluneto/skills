import csv


def number(text):
    return float(text) if text and text.strip() else None


def read_stops(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        return [{
            "id": row["id"],
            "name": row["name"],
            "lat": number(row["lat"]),
            "lon": number(row["lon"]),
            "mode": row.get("mode") or "bus",
            "station": row.get("station") or None,
            "closed": (row.get("closed") or "").strip().lower() == "yes",
            "replaced_by": row.get("replaced_by") or None,
        } for row in csv.DictReader(file)]


def read_points(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        return [(float(row["lat"]), float(row["lon"])) for row in csv.DictReader(file)]
