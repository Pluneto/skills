from collections import Counter, namedtuple

from .geo import metres_between

Found = namedtuple("Found", "id name metres")

PER_STATION = 2


class StopFinder:
    def __init__(self, stops=()):
        self._stops = {}
        for stop in stops:
            self.add(stop)

    def add(self, stop):
        self._stops[stop["id"]] = dict(stop)

    def update(self, stop_id, **fields):
        self._stops[stop_id].update(fields)

    def remove(self, stop_id):
        self._stops.pop(stop_id, None)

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

    def nearest(self, lat, lon, limit=5, mode=None):
        if limit < 0:
            raise ValueError("limit can't be negative")
        distances = {}
        for stop in self._stops.values():
            if stop.get("lat") is None or stop.get("lon") is None:
                continue
            shown = self._standing_in(stop)
            if shown is None or (mode and shown.get("mode") != mode):
                continue
            metres = round(metres_between(lat, lon, stop["lat"], stop["lon"]))
            distances[shown["id"]] = min(metres, distances.get(shown["id"], metres))
        found, stations = [], Counter()
        for stop_id, metres in sorted(distances.items(), key=lambda item: (item[1], item[0])):
            stop = self._stops[stop_id]
            station = stop.get("station")
            if station:
                stations[station] += 1
                if stations[station] > PER_STATION:
                    continue
            found.append(Found(stop_id, stop["name"], metres))
        return found[:limit] if limit else found
