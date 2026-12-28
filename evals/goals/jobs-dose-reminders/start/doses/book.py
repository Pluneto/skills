import json
from pathlib import Path

from . import times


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
            return {"reminders": []}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return {"reminders": data} if isinstance(data, list) else data

    def save(self, data):
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def add(self, person, text, at):
        data = self.load()
        number = max((reminder["id"] for reminder in data["reminders"]), default=0) + 1
        data["reminders"].append({"id": number, "person": person, "text": text, "at": times.to_text(at), "sent": False})
        self.save(data)
        return number

    def rows(self):
        for reminder in sorted(self.load()["reminders"], key=lambda reminder: reminder["id"]):
            state = "sent" if reminder.get("sent") else "waiting"
            yield reminder["id"], reminder["person"], reminder["at"], reminder["text"], state

    def remove(self, number):
        data = self.load()
        kept = [reminder for reminder in data["reminders"] if reminder["id"] != number]
        if len(kept) == len(data["reminders"]):
            raise UnknownReminder(number)
        data["reminders"] = kept
        self.save(data)

    def tick(self, now):
        data = self.load()
        lines = []
        for reminder in data["reminders"]:
            if not reminder.get("sent") and times.from_text(reminder["at"]) <= now:
                reminder["sent"] = True
                lines.append({"reminder": reminder["id"], "person": reminder["person"], "text": reminder["text"],
                              "due": reminder["at"], "sent_at": times.to_text(now)})
        if lines:
            self.save(data)
            with self.outbox.open("a", encoding="utf-8") as outbox:
                for line in lines:
                    outbox.write(json.dumps(line, ensure_ascii=False) + "\n")
