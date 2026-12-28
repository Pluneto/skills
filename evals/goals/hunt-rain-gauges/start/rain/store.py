import json
import os
from pathlib import Path

from rain import RainError


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.gauges = {}
        if self.path.exists():
            try:
                self.gauges = json.loads(self.path.read_text(encoding="utf-8"))["gauges"]
            except (OSError, ValueError, KeyError):
                raise RainError(f"{path}: is not a store") from None

    def add(self, found, name):
        """Take over what the file of this name says."""
        gauge = self.gauges.setdefault(found.gauge, {"place": found.place, "days": {}})
        gauge["place"] = found.place
        for day, entry in found.days.items():
            rounded = {key: round(value, 3) for key, value in entry.items()}
            gauge["days"][day.isoformat()] = {**rounded, "from": name}

    def save(self):
        temp = self.path.with_name(f".{self.path.name}.new")
        with temp.open("w", encoding="utf-8") as out:
            json.dump({"gauges": self.gauges}, out, indent=1, ensure_ascii=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, self.path)
