import gzip

from . import readings, store


def lines(sensor):
    found = []
    for path in sorted(store.archive_folder(sensor).glob("*.log.gz")):
        with gzip.open(path, "rb") as handle:
            found += handle.read().splitlines(keepends=True)
    return found


def without_repeats(found):
    return list(dict.fromkeys(reversed(found)))[::-1]


def archive(sensor, before):
    with store.locked(sensor):
        store.check(sensor)
        months, stay = {}, []
        for line in store.log_lines(sensor):
            reading = readings.parse(line)
            if reading and reading.at.date() < before:
                months.setdefault(reading.at.strftime("%Y-%m"), []).append(line.rstrip(b"\r\n") + b"\n")
            else:
                stay.append(line)
        if not months:
            return 0
        folder = store.archive_folder(sensor)
        store.make_folder(folder)
        for month, moved in sorted(months.items()):
            path = folder / f"{month}.log.gz"
            old = gzip.decompress(path.read_bytes()).splitlines(keepends=True) if path.exists() else []
            store.replace(path, gzip.compress(b"".join(without_repeats(old + moved))))
        store.replace(store.log_file(sensor), b"".join(stay))
        return sum(len(moved) for moved in months.values())
