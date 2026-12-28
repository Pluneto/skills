import json
import os
from pathlib import Path


def path():
    return Path(os.environ.get("GIVING_FILE", "giving.json"))


def load():
    if not path().exists():
        return {"donors": [], "gifts": []}
    return json.loads(path().read_text(encoding="utf-8"))


def save(data):
    draft = path().with_suffix(".tmp")
    draft.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(draft, path())
