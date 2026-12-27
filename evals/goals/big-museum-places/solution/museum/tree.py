from collections import Counter

from .errors import NotFound, Refused
from .names import levels, natural, shown


class Tree:
    def __init__(self, db):
        self.rows = {row[0]: row[1:] for row in db.execute("SELECT id, parent, name, capacity FROM places")}
        self.children = {}
        for place, (parent, name, _) in self.rows.items():
            self.children.setdefault(parent, {})[name.casefold()] = place
        self.own = Counter(dict(db.execute("SELECT place, sum(size) FROM objects GROUP BY place")))

    def find(self, path):
        place = 0
        for name in levels(path):
            place = self.children.get(place, {}).get(name.casefold())
            if place is None:
                raise NotFound(f"no place '{path}'")
        return place

    def chain(self, place):
        while place:
            yield place
            place = self.rows[place][0]

    def names(self, place):
        return [self.rows[one][1] for one in self.chain(place)][::-1]

    def path(self, place):
        return shown(self.names(place))

    def inside(self, place):
        found = [place]
        for one in found:
            found += self.children.get(one, {}).values()
        return found

    def used(self, place):
        return sum(self.own[one] for one in self.inside(place))

    def check_room(self, target, size, source=0):
        already = set(self.chain(source))
        for place in self.chain(target):
            capacity = self.rows[place][2]
            if place not in already and capacity is not None and self.used(place) + size > capacity:
                raise Refused(f"no room in '{self.path(place)}'")

    def in_order(self, parent=0):
        waiting = [parent]
        while waiting:
            place = waiting.pop()
            if place != parent:
                yield place
            below = self.children.get(place, {}).values()
            waiting += sorted(below, key=lambda one: natural(self.rows[one][1]), reverse=True)
