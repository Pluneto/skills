import os
import tempfile
from pathlib import Path

from subs import srt
from subs.model import SubsError


def read(path):
    try:
        raw = Path(path).read_bytes()
    except OSError as error:
        raise SubsError(f"{path}: {error.strerror}") from None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", "replace")
    ends = "\r\n" if text.partition("\n")[0].endswith("\r") else "\n"
    try:
        return srt.parse(text.replace("\r\n", "\n").replace("\r", "\n")), ends
    except SubsError as error:
        raise SubsError(f"{path}:{error}") from None


def save(path, text):
    path = Path(path)
    try:
        handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".subs-")
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(text.encode("utf-8"))
            os.chmod(temp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
            os.replace(temp, path)
        except BaseException:
            os.unlink(temp)
            raise
    except OSError as error:
        raise SubsError(f"{path}: {error.strerror}") from None
