import json
import os
from pathlib import Path


def load(path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data.setdefault("places", [])
    data.setdefault("objects", [])
    return data


def save(path, data):
    draft = Path(path).with_suffix(".tmp")
    draft.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(draft, path)
