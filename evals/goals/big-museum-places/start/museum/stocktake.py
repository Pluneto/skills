import sys
from pathlib import Path

from .collection import Collection
from .errors import NotFound
from .names import natural
from .programs import guarded


def compare(collection, place, scanned):
    expected = {found["id"].casefold(): found for found in collection.objects_in(place)}
    seen = {}
    for number in scanned:
        seen.setdefault(number.casefold(), number)
    for number, found in expected.items():
        if number not in seen and not found["loan"]:
            yield f"missing {found['id']}"
    unknown = []
    for number in sorted(seen.keys() - expected.keys(), key=natural):
        try:
            found = collection.get(number)
            yield f"not expected {found['id']} ({found['place']})"
        except NotFound:
            unknown.append(f"unknown {seen[number]}")
    yield from unknown


def main(argv=None):
    path, scan = argv or sys.argv[1:]

    def work():
        place, *scanned = [line.strip() for line in Path(scan).read_text(encoding="utf-8").splitlines() if line.strip()]
        lines = list(compare(Collection(path), place, scanned))
        for line in lines:
            print(line)
        return 1 if lines else 0

    return guarded(work)


if __name__ == "__main__":
    sys.exit(main())
