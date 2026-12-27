from collections import Counter, namedtuple
from itertools import takewhile

from .tree import Tree

Found = namedtuple("Found", "id name metres")

PER_STATION = 2


class StopFinder:
    def __init__(self, stops=()):
        self._stops = {}
        self._tree = Tree()
        for stop in stops:
            self.add(stop)

    def add(self, stop):
        self._stops[stop["id"]] = dict(stop)
        self._place(stop["id"])

    def _place(self, stop_id):
        stop = self._stops[stop_id]
        if stop.get("lat") is None or stop.get("lon") is None:
            self._tree.drop(stop_id)
        else:
            self._tree.put(stop_id, stop["lat"], stop["lon"])

    def update(self, stop_id, **fields):
        self._stops[stop_id].update(fields)
        if "lat" in fields or "lon" in fields:
            self._place(stop_id)

    def remove(self, stop_id):
        self._stops.pop(stop_id, None)
        self._tree.drop(stop_id)

    def get(self, stop_id):
        stop = self._stops.get(stop_id)
        return dict(stop) if stop else None

    def _standing_in(self, stop):
        passed = set()
        while stop and stop.get("closed"):
            if stop["id"] in passed:
                return None
            passed.add(stop["id"])
            stop = self._stops.get(stop.get("replaced_by"))
        return stop

    def _ranked(self, lat, lon, mode):
        seen, group, last = set(), [], None
        for exact, stop_id in self._tree.from_point(lat, lon):
            metres = round(exact)
            if metres != last:
                yield from sorted(group)
                group, last = [], metres
            shown = self._standing_in(self._stops[stop_id])
            if shown is None or shown["id"] in seen or (mode and shown.get("mode") != mode):
                continue
            seen.add(shown["id"])
            group.append((shown["id"], metres))
        yield from sorted(group)

    def nearest(self, lat, lon, limit=5, mode=None):
        if limit < 0:
            raise ValueError("limit can't be negative")
        found, stations = [], Counter()
        for stop_id, metres in self._ranked(lat, lon, mode):
            stop = self._stops[stop_id]
            station = stop.get("station")
            if station:
                stations[station] += 1
                if stations[station] > PER_STATION:
                    continue
            found.append(Found(stop_id, stop["name"], metres))
            if len(found) == limit:
                break
        return found

    def within(self, lat, lon, metres, mode=None):
        if metres < 0:
            raise ValueError("the distance can't be negative")
        near = takewhile(lambda item: item[1] <= metres, self._ranked(lat, lon, mode))
        return [Found(stop_id, self._stops[stop_id]["name"], distance) for stop_id, distance in near]
