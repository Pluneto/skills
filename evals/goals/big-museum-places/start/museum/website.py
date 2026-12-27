import csv
import sys

from .collection import Collection
from .names import natural
from .programs import guarded


def rows(collection):
    tops = [place["place"] for place in collection.places() if " / " not in place["place"]]
    found = [(one, top) for top in tops for one in collection.objects_in(top) if not one["loan"]]
    return [[one["id"], one["title"], top] for one, top in sorted(found, key=lambda pair: natural(pair[0]["id"]))]


def main(argv=None):
    path, = argv or sys.argv[1:]

    def work():
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["id", "title", "place"])
        writer.writerows(rows(Collection(path)))

    return guarded(work)


if __name__ == "__main__":
    sys.exit(main())
