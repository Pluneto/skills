import sys

from .collection import Collection
from .programs import guarded

LONGEST = 24


def label(found):
    title = found["title"]
    if len(title) > LONGEST:
        title = title[:LONGEST - 1] + "…"
    return f"{found['id']} | {title} | {found['place'].rpartition(' / ')[2]}"


def main(argv=None):
    path, place = argv or sys.argv[1:]

    def work():
        for found in Collection(path).objects_in(place):
            print(label(found))

    return guarded(work)


if __name__ == "__main__":
    sys.exit(main())
