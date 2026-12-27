import json
import os
import tempfile
import threading
from pathlib import Path

from league import clock


def write_json(path, data):
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=1, ensure_ascii=False)
        out.write("\n")
    os.chmod(temp, 0o644)
    os.replace(temp, path)


def match_id(match):
    return f"{match['home']}-{match['away']}"


def finished(name, match):
    day = clock.day_of(match["played"])
    return {"id": name, **match, "season": clock.season_of(day), "day": day.isoformat()}


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.lock = threading.RLock()
        self.league = json.loads((self.folder / "league.json").read_text(encoding="utf-8"))
        self.journal = self.folder / "journal.jsonl"
        self.file = self.folder / "matches.json"
        if self.file.exists():
            self.matches = json.loads(self.file.read_text(encoding="utf-8"))["matches"]
        else:
            self.matches = {}
            self.rebuild()

    @property
    def teams(self):
        return self.league["teams"]

    def rebuild(self):
        if self.journal.exists():
            for line in self.journal.read_text(encoding="utf-8").splitlines():
                self.apply(json.loads(line))
        self.save()

    def apply(self, entry):
        name = entry["id"]
        if entry["do"] == "delete":
            self.matches.pop(name, None)
        elif entry["do"] == "correct":
            self.matches[name] = {**self.matches[name], **entry["match"]}
        else:
            self.matches[name] = finished(name, entry["match"])

    def record(self, by, do, name, match=None):
        entry = {"at": clock.now(), "by": by, "do": do, "id": name}
        if match is not None:
            entry["match"] = match
        with self.journal.open("a", encoding="utf-8") as out:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.apply(entry)
        self.save()

    def save(self):
        write_json(self.file, {"matches": self.matches})

    def rename(self, team, name):
        self.teams[team]["name"] = name
        write_json(self.folder / "league.json", self.league)

    def of_season(self, season):
        return [match for match in self.matches.values() if match["season"] == season]
