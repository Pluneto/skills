import fcntl
import json
import os
from contextlib import contextmanager
from datetime import timedelta, timezone
from itertools import islice
from pathlib import Path
from zoneinfo import ZoneInfo

from . import schedule, times

MAX_LATE = timedelta(hours=3)
KEEP_DATES = 5


class UnknownReminder(Exception):
    pass


class Book:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "reminders.json"
        self.outbox = self.folder / "outbox.jsonl"

    def load(self):
        if not self.path.exists():
            return {"reminders": [], "zones": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return {"zones": {}, **({"reminders": data} if isinstance(data, list) else data)}

    def save(self, data):
        fresh = self.path.with_suffix(".new")
        fresh.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(fresh, self.path)

    @contextmanager
    def change(self):
        with (self.folder / ".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = self.load()
            yield data
            self.save(data)

    def _find(self, data, number):
        for reminder in data["reminders"]:
            if reminder["id"] == number:
                return reminder
        raise UnknownReminder(number)

    def _zone(self, data, person):
        name = data["zones"].get(person)
        return ZoneInfo(name) if name else timezone.utc

    def _add(self, person, text, fields):
        with self.change() as data:
            number = max((reminder["id"] for reminder in data["reminders"]), default=0) + 1
            data["reminders"].append({"id": number, "person": person, "text": text, **fields})
        return number

    def add(self, person, text, at):
        return self._add(person, text, {"at": times.to_text(at), "sent": False})

    def add_repeating(self, person, text, clock, every, now):
        return self._add(person, text, {"clock": clock, "every": every, "since": times.to_text(now), "paused": False,
                                        "sent_dates": []})

    def set_zone(self, person, zone, now):
        with self.change() as data:
            if data["zones"].get(person) == zone:
                return
            data["zones"][person] = zone
            for reminder in data["reminders"]:
                if reminder["person"] == person and "every" in reminder:
                    reminder["since"] = times.to_text(now)

    def pause(self, number):
        with self.change() as data:
            self._repeating(data, number)["paused"] = True

    def resume(self, number, now):
        with self.change() as data:
            reminder = self._repeating(data, number)
            if reminder["paused"]:
                reminder.update(paused=False, since=times.to_text(now))

    def _repeating(self, data, number):
        reminder = self._find(data, number)
        if "every" not in reminder:
            raise UnknownReminder(f"{number} that repeats")
        return reminder

    def coming(self, number, count, now):
        data = self.load()
        reminder = self._repeating(data, number)
        if reminder["paused"]:
            return []
        return islice(schedule.coming(reminder, self._zone(data, reminder["person"]), now), count)

    def rows(self):
        for reminder in sorted(self.load()["reminders"], key=lambda reminder: reminder["id"]):
            if "every" in reminder:
                state = "paused" if reminder["paused"] else "active"
                time = f"{reminder['every']} {reminder['clock']}"
                yield reminder["id"], reminder["person"], time, reminder["text"], state
                continue
            state = "sent" if reminder.get("sent") else "waiting"
            yield reminder["id"], reminder["person"], reminder["at"], reminder["text"], state

    def remove(self, number):
        with self.change() as data:
            data["reminders"].remove(self._find(data, number))

    def tick(self, now):
        with self.change() as data:
            due = [(reminder, self._due(data, reminder, now)) for reminder in data["reminders"]]
            lines = [{"reminder": reminder["id"], "person": reminder["person"], "text": reminder["text"],
                      "due": moment, "sent_at": times.to_text(now)} for reminder, moment in due if moment]
            self.save(data)
            if lines:
                with self.outbox.open("a", encoding="utf-8") as outbox:
                    outbox.write("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines))

    def _due(self, data, reminder, now):
        if "every" not in reminder:
            if reminder.get("sent") or times.from_text(reminder["at"]) > now:
                return None
            reminder["sent"] = True
            return reminder["at"]
        if reminder["paused"]:
            return None
        found = schedule.last_due(reminder, self._zone(data, reminder["person"]), times.from_text(reminder["since"]), now)
        if found is None:
            return None
        date, moment = found
        reminder["since"] = times.to_text(moment)
        if now - moment > MAX_LATE:
            return None
        reminder["sent_dates"] = [*reminder["sent_dates"], date.isoformat()][-KEEP_DATES:]
        return times.to_text(moment)
