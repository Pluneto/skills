import random
import sys
import time
import unittest
from collections import Counter
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from stops import StopFinder

SPEED = "'with 40,000 stops, 3,000 calls of `nearest` with the default limit have to finish within 10 seconds'"
SAME = "'the same stops have to come out in the same order with the same distances'"


def stop(stop_id, lat, lon, **more):
    return {"id": stop_id, "name": f"Name {stop_id}", "lat": lat, "lon": lon, "mode": "bus", **more}


def metres_between(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return round(2 * 6_371_000 * asin(sqrt(min(a, 1))))


def by_hand(stops, lat, lon, limit=5, mode=None, metres=None):
    best = {}
    for one in stops.values():
        if one["lat"] is None or one["lon"] is None:
            continue
        shown, passed = one, set()
        while shown and shown.get("closed"):
            if shown["id"] in passed:
                shown = None
                break
            passed.add(shown["id"])
            shown = stops.get(shown.get("replaced_by"))
        if shown and (not mode or shown["mode"] == mode):
            away = metres_between(lat, lon, one["lat"], one["lon"])
            best[shown["id"]] = min(away, best.get(shown["id"], away))
    found, stations = [], Counter()
    for stop_id, away in sorted(best.items(), key=lambda item: (item[1], item[0])):
        station = stops[stop_id].get("station")
        stations[station] += 1
        if metres is not None and away > metres or metres is None and station and stations[station] > 2:
            continue
        found.append((stop_id, stops[stop_id]["name"], away))
    return found[:limit] if limit and metres is None else found


def country(rng, amount=40_000):
    towns = [(rng.uniform(47, 55), rng.uniform(-3, 15)) for _ in range(12)]
    return [stop(f"S{n}", lat + rng.gauss(0, 0.05), lon + rng.gauss(0, 0.08), mode=rng.choice(("bus", "bus", "bus", "tram")))
            for n in range(amount) for lat, lon in [towns[n % 12]]]


class HardStops(unittest.TestCase):
    def quick(self, stops, points, **asked):
        finder = StopFinder(stops)
        kept = {}
        began = time.process_time()
        for turn, point in enumerate(points):
            found = finder.nearest(*point, **asked)
            self.assertLess(time.process_time() - began, 10, f"{SPEED}, only {turn} calls")
            if turn % 1000 == 0:
                kept[point] = found
        known = {one["id"]: one for one in stops}
        for point, found in kept.items():
            self.assertEqual([tuple(one) for one in found], by_hand(known, *point, **asked), SAME)

    def test_speed_for_a_kind_of_stop_that_is_rare(self):
        rng = random.Random(1)
        stops = country(rng)
        for one in rng.sample(stops, 60):
            one["mode"] = "ferry"
        self.quick(stops, [(rng.uniform(47, 55), rng.uniform(-3, 15)) for _ in range(3000)], mode="ferry")

    def test_speed_for_points_far_from_every_stop(self):
        rng = random.Random(2)
        self.quick(country(rng), [(rng.uniform(-60, 85), rng.uniform(-180, 180)) for _ in range(3000)])

    def test_speed_when_most_stops_are_closed(self):
        rng = random.Random(3)
        stops = country(rng)
        for one in stops:
            one["closed"] = rng.random() < 0.997
        self.quick(stops, [(one["lat"], one["lon"]) for one in rng.sample(stops, 3000)])

    def test_speed_when_the_feed_changes_stops_that_replace_several_others(self):
        rng = random.Random(5)
        stops = [stop(f"S{n}", 53.35 + rng.gauss(0, 0.2), -6.26 + rng.gauss(0, 0.2)) for n in range(40_000)]
        for one in stops[400:8_400]:
            one.update(closed=True, replaced_by=f"S{rng.randrange(400)}")
        finder, known = StopFinder(stops), {one["id"]: one for one in stops}
        began = time.process_time()
        for turn in range(3000):
            stop_id = f"S{rng.randrange(400)}"
            fields = {"closed": not known[stop_id].get("closed")}
            finder.update(stop_id, **fields)
            known[stop_id].update(fields)
            point = 53.35 + rng.gauss(0, 0.2), -6.26 + rng.gauss(0, 0.2)
            found = finder.nearest(*point)
            self.assertLess(time.process_time() - began, 10, "'The live feed also closes, reopens and moves stops all the time. If one `update` comes "
                            f"before each of those calls, it still has to be within 10 seconds', only {turn} calls")
        self.assertEqual([tuple(one) for one in found], by_hand(known, *point), SAME)

    def test_changes_across_the_date_line_and_between_kinds(self):
        rng = random.Random(4)

        def place():
            return {"lat": -17 + rng.randrange(-40, 40) / 1000, "lon": rng.choice((180, -180)) + rng.randrange(-40, 40) / 1000}

        known = {f"S{n}": stop(f"S{n}", **place(), mode=rng.choice(("bus", "tram", "ferry"))) for n in range(80)}
        finder = StopFinder(known.values())
        for turn in range(500):
            stop_id = f"S{rng.randrange(80)}"
            fields = rng.choice((place(), {"lat": None}, {"closed": True}, {"closed": False}, {"mode": rng.choice(("bus", "tram", "ferry"))},
                                 {"replaced_by": f"S{rng.randrange(80)}", "closed": True}, {"replaced_by": None}, {"station": "Central"}))
            finder.update(stop_id, **fields)
            known[stop_id].update(fields)
            lat, lon = place().values()
            for mode in (None, "ferry"):
                self.assertEqual([tuple(one) for one in finder.nearest(lat, lon, mode=mode)], by_hand(known, lat, lon, mode=mode),
                                 f"'An answer always reflects every change made before it.' After change {turn}: {stop_id} {fields}")
                self.assertEqual([tuple(one) for one in finder.within(lat, lon, 3000, mode=mode)], by_hand(known, lat, lon, mode=mode, metres=3000),
                                 "'It follows the same rules as `nearest` for distances, closed stops, modes and order'")

    def test_many_stops_on_one_spot(self):
        stops = [stop(f"P{n}", 50, 8, station="Central") for n in range(1500)] + [stop(f"Q{n}", 50, 8) for n in range(12)] + [stop("far", 60, 8)]
        finder = StopFinder(stops)
        self.assertEqual([one.id for one in finder.nearest(50, 8)], ["P0", "P1", "Q0", "Q1", "Q10"],
                         "'Stops at the same rounded distance are ordered by id as text' and 'At most two stops with the same `station`'")
        self.assertEqual([one.id for one in finder.nearest(50, 8, limit=0)][-2:], ["Q9", "far"], "'`limit=0` gives all stops'")

    def test_within_compares_the_rounded_distance(self):
        degree = 6_371_000 * radians(1)
        finder = StopFinder([stop("a", 0, 110.6 / degree), stop("b", 0, -111.4 / degree), stop("c", 0, 111.6 / degree)])
        promise = "'rounded to whole metres' and 'everything up to and including that distance'"
        self.assertEqual([tuple(one)[::2] for one in finder.within(0, 0, 111)], [("a", 111), ("b", 111)], promise)
        self.assertEqual([one.id for one in finder.within(0, 0, 110)], [], promise)
        self.assertEqual([one.id for one in finder.within(0, 0, 112)], ["a", "b", "c"], promise)


if __name__ == "__main__":
    unittest.main()
