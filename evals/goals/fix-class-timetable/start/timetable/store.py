import json
import os
from pathlib import Path


class NotFound(Exception):
    pass


def path():
    return Path(os.environ.get("TIMETABLE_FILE", "timetable.json"))


def load():
    if not path().exists():
        return {"zone": "Europe/Dublin", "courses": []}
    return json.loads(path().read_text(encoding="utf-8"))


def save(data):
    draft = path().with_suffix(".tmp")
    draft.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(draft, path())


def find(data, course_id):
    for course in data["courses"]:
        if course["id"] == course_id:
            return course
    raise NotFound(f"no course '{course_id}'")
