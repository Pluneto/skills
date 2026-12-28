import json
import os
import tempfile
from datetime import date, datetime
from pathlib import Path

PHOTO_ENDINGS = {".jpg", ".jpeg", ".png", ".heic"}
COMPANION_ENDINGS = {".xmp", ".aae", ".wav"}


class PhotoboxError(Exception):
    pass


def folder():
    return Path(os.environ.get("PHOTOBOX", "."))


def file_of(photo):
    return folder() / photo


def load():
    path = folder() / "photobox.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for key in ("photos", "albums", "covers"):
        data.setdefault(key, {})
    return data


def write_json(path, data):
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.chmod(temp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(temp, path)


def save(data):
    write_json(folder() / "photobox.json", data)


def get(data, photo):
    if photo not in data["photos"]:
        raise PhotoboxError(f"{photo} is not in the library")
    return data["photos"][photo]


def taken_at(entry):
    text = entry.get("taken")
    if not text:
        return None
    return datetime.strptime(text, "%Y:%m:%d %H:%M:%S") if text[4] == ":" else datetime.fromisoformat(text)


def companions(photo):
    path = file_of(photo)
    if not path.parent.is_dir():
        return []
    return sorted(other for other in path.parent.iterdir() if other.suffix.lower() in COMPANION_ENDINGS
                  and other.stem.lower() in (path.stem.lower(), path.name.lower()))


def scan(data):
    found = []
    for path in sorted(folder().rglob("*")):
        name = path.relative_to(folder()).as_posix()
        if path.suffix.lower() in PHOTO_ENDINGS and path.is_file() and name not in data["photos"]:
            data["photos"][name] = {"added": date.today().isoformat()}
            found.append(name)
    return found


def remove(data, photo):
    get(data, photo)
    for path in [file_of(photo), *companions(photo)]:
        path.unlink(missing_ok=True)
    del data["photos"][photo]
    for album in data["albums"].values():
        if photo in album:
            album.remove(photo)
    data["covers"] = {album: cover for album, cover in data["covers"].items() if cover != photo}


def problems(data):
    for photo in sorted(data["photos"]):
        if not file_of(photo).exists():
            yield f"missing file: {photo}"
    for album, photos in sorted(data["albums"].items()):
        for photo in photos:
            if photo not in data["photos"]:
                yield f"album {album} has an unknown photo: {photo}"
    for album, cover in sorted(data["covers"].items()):
        if cover not in data["albums"].get(album, []):
            yield f"cover of {album} is not in the album: {cover}"
