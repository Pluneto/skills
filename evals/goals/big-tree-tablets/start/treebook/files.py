import os
import tempfile
from datetime import date
from pathlib import Path

from .errors import BookError


def folder():
    return Path(os.environ.get("TREEBOOK", "."))


def today():
    return os.environ.get("TREEBOOK_TODAY") or date.today().isoformat()


def read(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as error:
        raise BookError(f"cannot read {path}: {error}")


def replace(path, text):
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
        out.write(text)
    os.chmod(temp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(temp, path)
