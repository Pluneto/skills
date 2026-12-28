from collections import Counter, namedtuple
from heapq import merge
from itertools import takewhile
from operator import itemgetter

from .tree import Tree

Found = namedtuple("Found", "id name metres")

PER_STATION = 2


class StopFinder:
    def __init__(self, stops=()):
        self._stops = {}
        self._trees = {}
        self._groups = {}
        for stop in stops:
            self.add(stop)

    def add(self, stop):
        self._stops[stop["id"]] = dict(stop)
        self._place(stop["id"])

    def _group(self, stop):
        if stop is None or stop.get("lat") is None or stop.get("lon") is None:
            return None
        if stop.get("closed"):
            return ("closed",) if stop.get("replaced_by") is not None else None
        return "open", stop.get("mode")

    def _place(self, stop_id):
        stop = self._stops.get(stop_id)
        group, old = self._group(stop), self._groups.pop(stop_id, None)
        if old and old != group:
            self._trees[old].drop(stop_id)
        if group:
            self._trees.setdefault(group, Tree()).put(stop_id, stop["lat"], stop["lon"])
            self._groups[stop_id] = group

    def _by_distance(self, lat, lon, mode):
        groups = [group for group in self._trees if not mode or group in (("closed",), ("open", mode))]
        return merge(*(self._trees[group].from_point(lat, lon) for group in groups), key=itemgetter(0))

    def update(self, stop_id, **fields):
        self._stops[stop_id].update(fields)
        if fields.keys() & {"lat", "lon", "closed", "replaced_by", "mode"}:
            self._place(stop_id)

    def remove(self, stop_id):
        self._stops.pop(stop_id, None)
        self._place(stop_id)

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
        for exact, stop_id in self._by_distance(lat, lon, mode):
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
