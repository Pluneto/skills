import json
import os
import tempfile
from pathlib import Path


class ClubError(Exception):
    pass


def path():
    return Path(os.environ.get("CLUBROLL", "members.json"))


def load():
    if not path().exists():
        return {"next_no": 1, "members": []}
    return json.loads(path().read_text(encoding="utf-8"))


def save(data):
    handle, temp = tempfile.mkstemp(dir=path().parent, prefix=path().name + ".")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(temp, path())
