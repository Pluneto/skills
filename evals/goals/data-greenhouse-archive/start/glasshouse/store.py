import fcntl
import os
from contextlib import contextmanager
from pathlib import Path


class GlasshouseError(Exception):
    pass


def folder():
    return Path(os.environ.get("GLASSHOUSE", "data"))


def log_file(sensor):
    return folder() / f"{sensor}.log"


@contextmanager
def locked(sensor):
    locks = folder() / ".locks"
    locks.mkdir(parents=True, exist_ok=True)
    with open(locks / sensor, "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def sensors():
    return sorted(path.stem for path in folder().glob("*.log"))


def check(sensor):
    if sensor not in sensors():
        raise GlasshouseError(f"no sensor {sensor}")


def lines(sensor):
    with open(log_file(sensor), "rb") as handle:
        return handle.read().splitlines(keepends=True)


def append(sensor, line):
    with locked(sensor), open(log_file(sensor), "a+b") as handle:
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                line = b"\n" + line
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())


def rename(sensor, new):
    with locked(min(sensor, new)), locked(max(sensor, new)):
        check(sensor)
        if new in sensors():
            raise GlasshouseError(f"there is a sensor {new} already")
        os.rename(log_file(sensor), log_file(new))


def forget(sensor):
    with locked(sensor):
        check(sensor)
        log_file(sensor).unlink()
