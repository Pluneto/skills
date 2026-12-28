import fcntl
import os
import shutil
from contextlib import contextmanager
from pathlib import Path


class GlasshouseError(Exception):
    pass


def folder():
    return Path(os.environ.get("GLASSHOUSE", "data"))


def log_file(sensor):
    return folder() / f"{sensor}.log"


def archive_folder(sensor):
    return folder() / "archive" / sensor


def sync_folder(path):
    handle = os.open(path, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def make_folder(path):
    path.mkdir(parents=True, exist_ok=True)
    for made in (path, path.parent, path.parent.parent):
        sync_folder(made)


def replace(path, content):
    temp = path.with_name(path.name + ".tmp")
    with open(temp, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(temp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(temp, path)
    sync_folder(path.parent)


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


def log_lines(sensor):
    with open(log_file(sensor), "rb") as handle:
        return handle.read().splitlines(keepends=True)


def append(sensor, line):
    with locked(sensor):
        if not log_file(sensor).exists():
            shutil.rmtree(archive_folder(sensor), ignore_errors=True)
        add_line(sensor, line)


def add_line(sensor, line):
    with open(log_file(sensor), "a+b") as handle:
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
        shutil.rmtree(archive_folder(new), ignore_errors=True)
        if archive_folder(sensor).exists():
            make_folder(archive_folder(new))
            for path in archive_folder(sensor).glob("*.log.gz"):
                os.link(path, archive_folder(new) / path.name)
            sync_folder(archive_folder(new))
        os.rename(log_file(sensor), log_file(new))
        sync_folder(folder())
        shutil.rmtree(archive_folder(sensor), ignore_errors=True)


def forget(sensor):
    with locked(sensor):
        check(sensor)
        if archive_folder(sensor).exists():
            shutil.rmtree(archive_folder(sensor))
        log_file(sensor).unlink()
        log_file(sensor).with_name(f"{sensor}.log.tmp").unlink(missing_ok=True)
