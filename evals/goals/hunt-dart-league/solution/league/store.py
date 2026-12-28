import contextlib
import fcntl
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


def stamp(path):
    try:
        found = path.stat()
    except FileNotFoundError:
        return None
    return found.st_ino, found.st_size, found.st_mtime_ns


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.guard = threading.RLock()
        self.depth = 0
        self.journal = self.folder / "journal.jsonl"
        self.file = self.folder / "matches.json"
        self.config = self.folder / "league.json"
        self.league, self.matches, self.handed_out, self.seen, self.generation = {}, {}, {}, None, 0
        with self.lock:
            pass

    @property
    @contextlib.contextmanager
    def lock(self):
        with self.guard:
            if self.depth:
                yield
                return
            folder = os.open(self.folder, os.O_RDONLY)
            self.depth = 1
            try:
                fcntl.flock(folder, fcntl.LOCK_EX)
                self.refresh()
                yield
            finally:
                self.depth = 0
                os.close(folder)

    @property
    def teams(self):
        return self.league["teams"]

    @property
    def zone(self):
        return self.league["zone"]

    def refresh(self):
        if self.seen == (stamp(self.config), stamp(self.journal)):
            return
        self.league = json.loads(self.config.read_text(encoding="utf-8"))
        self.matches, self.handed_out = {}, {}
        if self.journal.exists():
            for line in self.journal.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self.apply(json.loads(line))
        self.save()

    def finished(self, match):
        day = clock.day_of(match["played"], self.zone)
        season = clock.season_of(day)
        return {"id": f"{season}-{match['home']}-{match['away']}", **match, "season": season, "day": day.isoformat(), "corrected": None}

    def apply(self, entry):
        if entry["do"] == "report":
            match = entry["match"]
            if entry["by"] == "import" and match["played"].endswith("Z"):
                match = {**match, "played": clock.from_the_pub(match["played"][:-1], self.zone)}
            made = self.finished(match)
            self.matches.pop(made["id"], None)
            self.matches[made["id"]] = made
            self.handed_out[entry["id"]] = made["id"]
            return
        name = self.handed_out.get(entry["id"])
        if entry["do"] == "delete":
            self.matches.pop(name, None)
        elif name in self.matches:
            self.matches[name] = {**self.matches[name], **entry["match"], "corrected": clock.day_of(entry["at"], self.zone).isoformat()}

    def record(self, by, do, name, match=None):
        entry = {"at": clock.now(), "by": by, "do": do, "id": name}
        if match is not None:
            entry["match"] = match
        with self.journal.open("a", encoding="utf-8") as out:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.apply(entry)
        self.save()

    def save(self):
        data = {"matches": self.matches}
        try:
            same = json.loads(self.file.read_text(encoding="utf-8")) == data
        except (OSError, ValueError):
            same = False
        if not same:
            write_json(self.file, data)
        self.seen = stamp(self.config), stamp(self.journal)
        self.generation += 1

    def rename(self, team, name):
        self.teams[team]["name"] = name
        write_json(self.config, self.league)
        self.save()

    def of_season(self, season, until=None):
        return [match for match in self.matches.values()
                if match["season"] == season and (until is None or match["day"] <= until.isoformat())]

    def find(self, name):
        if name in self.matches:
            return self.matches[name]
        pair = [match for match in self.matches.values() if f"{match['home']}-{match['away']}" == name]
        return max(pair, key=lambda match: clock.read_moment(match["played"]), default=None)
