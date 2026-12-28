import os
import tempfile
from pathlib import Path

from subs import srt, vtt
from subs.model import Cue, Document, SubsError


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
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    try:
        return vtt.parse(text) if vtt.is_vtt(text) else Document("srt", srt.parse(text)), ends
    except SubsError as error:
        raise SubsError(f"{path}:{error}") from None


def convert(document, kind):
    if document.kind == kind:
        return document
    change = vtt.to_srt if kind == "srt" else vtt.from_srt
    return Document(kind, [Cue(c.start, c.end, change(c.text), c.line) for c in document.cues])


def show(document):
    return srt.write(document.cues) if document.kind == "srt" else vtt.write(document)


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
