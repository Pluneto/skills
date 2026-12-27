import re
from dataclasses import dataclass, replace

TIME = re.compile(r"(\d{1,3}):([0-5]\d):([0-5]\d)[,.](\d{1,3})")


class SubsError(Exception):
    pass


@dataclass(frozen=True)
class Cue:
    start: int
    end: int
    text: str
    line: int = 0


def read_time(text):
    match = TIME.fullmatch(text)
    if not match:
        return None
    hours, minutes, seconds, part = match.groups()
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(part.ljust(3, "0"))


def show_time(ms, mark=","):
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}{mark}{ms:03}"


def shift(cues, ms):
    moved = [replace(c, start=max(0, c.start + ms), end=c.end + ms) for c in cues]
    kept = [c for c in moved if c.end > 0]
    return kept, len(moved) - len(kept)


def in_order(cues):
    return sorted(cues, key=lambda c: c.start)
