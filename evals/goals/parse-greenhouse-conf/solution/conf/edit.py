import contextlib
import fcntl
import os
import re
import tempfile
from pathlib import Path

from conf.check import problems
from conf.parser import COMMENT, QUOTED, SETTING, ConfError, effective, expand, read_text, scan


@contextlib.contextmanager
def locked(path):
    folder = os.open(Path(path).resolve().parent, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX)
        yield
    finally:
        os.close(folder)


def save(path, text):
    target = Path(path).resolve()
    old = target.stat()
    handle, temp = tempfile.mkstemp(dir=target.parent, prefix=".conf-")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(text.encode("utf-8"))
            file.flush()
            if (os.stat(temp).st_uid, os.stat(temp).st_gid) != (old.st_uid, old.st_gid):
                os.chown(temp, old.st_uid, old.st_gid)
            os.chmod(temp, old.st_mode & 0o7777)
            os.fsync(file.fileno())
        os.replace(temp, target)
    except BaseException:
        os.unlink(temp)
        raise


def written(value):
    plain = value == value.strip() and value and not value.startswith(('"', "#")) and not re.search(r"[ \t]#|[\r\n]", value)
    if plain:
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def with_value(line, value):
    start = SETTING.fullmatch(line).start(2)
    rest = line[start:]
    lead = rest[:len(rest) - len(rest.lstrip())]
    quoted = QUOTED.fullmatch(rest.strip())
    if quoted:
        end = len(lead) + quoted.end(1) + 1
    else:
        comment = COMMENT.search(rest)
        end = len(rest[:comment.start() if comment else len(rest)].rstrip())
    if end <= len(lead):
        lead, end = " ", len(rest[:end].rstrip())
    return line[:start] + lead + written(value) + rest[end:]


class File:
    def __init__(self, path):
        self.path, self.text = path, read_text(path)
        self.lines = self.text.split("\n")
        self.items = scan(self.text, path)
        self.settings = expand(self.items, path)
        self.end = "\r" if self.lines[0].endswith("\r") else ""

    def set(self, key, value):
        mine = [n for n, item in enumerate(self.items) if item.kind == "setting" and item.key == key]
        blocked = max((n for n, item in enumerate(self.items) if item.kind == "include"
                       and key in effective(expand([item], self.path))), default=-1)
        lines = list(self.lines)
        if mine and mine[-1] > blocked:
            first, *more = self.items[mine[-1]].lines
            body = lines[first - 1].rstrip("\r")
            lines[first - 1] = with_value(body, value) + lines[first - 1][len(body):]
            for number in reversed(more):
                line = lines[number - 1]
                comment = COMMENT.search(line)
                if comment:
                    space = line[:len(line) - len(line.lstrip())]
                    lines[number - 1] = space + line[comment.start():].lstrip()
                else:
                    del lines[number - 1]
            return "\n".join(lines)
        return self.added(key, value, blocked)

    def added(self, key, value, blocked):
        section, _, name = key.rpartition(".")
        new = f"{name} = {written(value)}{self.end}"
        places = [n for n, item in enumerate(self.items) if item.section == section and n >= max(blocked, 0)]
        lines = list(self.lines)
        if places:
            lines.insert(self.items[places[-1]].lines[-1], new)
        elif not section:
            if blocked >= 0:
                raise ConfError(f"{self.path}: {key} is set by an included file after the first section")
            lines.insert(0, new)
        else:
            if lines[-1] == "":
                lines.pop()
            else:
                lines[-1] += self.end
            if any(line.strip() for line in lines):
                lines.append(self.end)
            lines += [f"[{section}]{self.end}", new, ""]
        return "\n".join(lines)

    def unset(self, key):
        if key not in effective(self.settings):
            raise ConfError(f"{key} is not set")
        others = [s for s in self.settings if s.key == key and s.path != self.path]
        if others:
            raise ConfError(f"{key} is set in {others[-1].path}, line {others[-1].line}")
        gone = {n for item in self.items if item.kind == "setting" and item.key == key for n in item.lines}
        return "\n".join(line for number, line in enumerate(self.lines, 1) if number not in gone)


def complaints(settings):
    return {(setting.key, message) for setting, message in problems(effective(settings))}


def set_value(path, key, value):
    with locked(path):
        file = File(path)
        text = file.set(key, value)
        after = expand(scan(text, path), path)
        found = complaints(after)
        for name, message in sorted(found):
            if name == key or (name, message) not in complaints(file.settings):
                raise ConfError(f"{key} can't be {value}: {message}")
        if effective(after)[key].value != value:
            raise ConfError(f"{path}: {key} can't be changed here")
        if text != file.text:
            save(path, text)


def unset_value(path, key):
    with locked(path):
        save(path, File(path).unset(key))
