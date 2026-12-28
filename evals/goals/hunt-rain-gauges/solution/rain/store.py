import json
import os
from pathlib import Path

from rain import RainError
from rain.readers import SOURCES


def sorted_out(gauges):
    """Gauges whose key has no source yet, by the files their days came from."""
    found = {}
    for key, gauge in gauges.items():
        for day, entry in gauge["days"].items():
            source = SOURCES.get(Path(entry["from"]).suffix.lower(), "sheet")
            name = key if ":" in key else f"{source}:{key}"
            found.setdefault(name, {**gauge, "days": {}})["days"][day] = entry
    return found


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.gauges = {}
        if self.path.exists():
            try:
                self.gauges = sorted_out(json.loads(self.path.read_text(encoding="utf-8"))["gauges"])
            except (OSError, ValueError, KeyError):
                raise RainError(f"{path}: is not a store") from None

    def add(self, found, name):
        """Take over what the file of this name says, in place of what it said before."""
        gauge = self.gauges.setdefault(found.gauge, {"place": found.place, "days": {}})
        gauge["place"] = found.place
        gauge["days"] = {day: entry for day, entry in gauge["days"].items() if entry["from"] != name}
        for day, entry in found.days.items():
            gauge["days"][day.isoformat()] = {**entry, "from": name}

    def save(self):
        temp = self.path.with_name(f".{self.path.name}.new")
        with temp.open("w", encoding="utf-8") as out:
            json.dump({"gauges": self.gauges}, out, indent=1, ensure_ascii=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, self.path)
