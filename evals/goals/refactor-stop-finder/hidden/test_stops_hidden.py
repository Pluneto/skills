import random
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from stops import StopFinder


def stop(stop_id, lat, lon, **more):
    return {"id": stop_id, "name": f"Name {stop_id}", "lat": lat, "lon": lon, "mode": "bus", **more}


def metres_between(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return round(2 * 6_371_000 * asin(sqrt(min(a, 1))))


class Slow:
    def __init__(self, stops):
        self.stops = {s["id"]: dict(s) for s in stops}

    def ranked(self, lat, lon, mode=None):
        best = {}
        for one in self.stops.values():
            if one["lat"] is None or one["lon"] is None:
                continue
            shown, passed = one, set()
            while shown and shown.get("closed"):
                if shown["id"] in passed:
                    shown = None
                    break
                passed.add(shown["id"])
                shown = self.stops.get(shown.get("replaced_by"))
            if shown and (not mode or shown["mode"] == mode):
                metres = metres_between(lat, lon, one["lat"], one["lon"])
                best[shown["id"]] = min(metres, best.get(shown["id"], metres))
        return sorted(best.items(), key=lambda item: (item[1], item[0]))

    def nearest(self, lat, lon, limit=5, mode=None):
        found, stations = [], Counter()
        for stop_id, metres in self.ranked(lat, lon, mode):
            station = self.stops[stop_id].get("station")
            stations[station] += 1
            if not station or stations[station] <= 2:
                found.append((stop_id, self.stops[stop_id]["name"], metres))
        return found[:limit] if limit else found

    def within(self, lat, lon, metres, mode=None):
        return [(i, self.stops[i]["name"], m) for i, m in self.ranked(lat, lon, mode) if m <= metres]


def city(rng, amount, lat=53.35, lon=-6.26, spread=0.2, **more):
    return [stop(f"S{n}", lat + rng.gauss(0, spread), lon + rng.gauss(0, spread), mode=rng.choice(("bus", "bus", "tram")), **more)
            for n in range(amount)]


class Stops(unittest.TestCase):
    def same(self, stops, points, **asked):
        finder, slow = StopFinder(stops), Slow(stops)
        for lat, lon in points:
            for limit in (1, 5, 12, 0):
                self.assertEqual([tuple(f) for f in finder.nearest(lat, lon, limit, **asked)],
                                 slow.nearest(lat, lon, limit, **asked), (lat, lon, limit))
            for metres in (0, 700, 25_000):
                self.assertEqual([tuple(f) for f in finder.within(lat, lon, metres, **asked)],
                                 slow.within(lat, lon, metres, **asked), (lat, lon, metres))

    def test_city(self):
        rng = random.Random(1)
        points = [(53.35 + rng.gauss(0, 0.2), -6.26 + rng.gauss(0, 0.2)) for _ in range(25)]
        self.same(city(rng, 600), points)

    def test_mode(self):
        rng = random.Random(2)
        stops = city(rng, 300) + [stop("ferry", 51.9, -8.4, mode="ferry")]
        self.same(stops, [(53.3, -6.2), (53.5, -6.4)], mode="tram")
        self.same(stops, [(53.3, -6.2)], mode="ferry")
        self.assertEqual(StopFinder(stops).nearest(53.3, -6.2, mode="gondola"), [])

    def test_equal_rounded_distances_are_ordered_by_id_as_text(self):
        stops = [stop(f"S{n}", 0.001 + n * 1e-7, 0.001) for n in range(20)] + [stop("S100", 0.0010015, -0.001)]
        self.same(stops, [(0, 0), (0.001, 0.001)])
        self.assertEqual([f.id for f in StopFinder(stops[:11]).nearest(0, 0.001, 4)], ["S0", "S1", "S10", "S2"])

    def test_points_far_from_every_stop(self):
        self.same(city(random.Random(3), 200), [(-40, 170), (0, 0), (53.35, 173.7), (-53.35, 173.74), (90, 0)])

    def test_date_line(self):
        rng = random.Random(4)
        stops = [stop(f"S{n}", -17 + rng.gauss(0, 0.1), rng.choice((180, -180)) + rng.gauss(0, 0.1)) for n in range(200)]
        self.same([{**s, "lon": (s["lon"] + 180) % 360 - 180} for s in stops], [(-17, 179.99), (-17, -179.99), (-17.1, 180), (-17, -180)])

    def test_both_ways_of_counting_longitude(self):
        rng = random.Random(5)
        stops = [{**s, "lon": s["lon"] + rng.choice((0, 360))} for s in city(rng, 300)]
        self.same(stops, [(53.35, -6.26), (53.35, 353.74), (53.3, 353.9)])

    def test_poles(self):
        rng = random.Random(6)
        stops = [stop(f"N{n}", 90 - rng.random() / 5, rng.uniform(-180, 180)) for n in range(100)]
        stops += [stop(f"P{n}", -90 + rng.random() / 5, rng.uniform(-180, 180)) for n in range(100)] + [stop("X", 90, 12)]
        self.same(stops, [(90, 0), (89.95, 20), (89.95, -160), (-89.9, 100), (-90, 5)])

    def test_closed_stops_and_their_replacements(self):
        rng = random.Random(7)
        stops = city(rng, 400, spread=0.05)
        for one in stops:
            one["closed"] = rng.random() < 0.5
            one["replaced_by"] = rng.choice((None, "gone", f"S{rng.randrange(400)}", f"S{rng.randrange(400)}"))
        points = [(53.35 + rng.gauss(0, 0.05), -6.26 + rng.gauss(0, 0.05)) for _ in range(15)]
        self.same(stops, points)
        self.same(stops, points, mode="tram")

    def test_far_replacement_is_near(self):
        stops = [stop("old", 53.3501, -6.26, closed=True, replaced_by="new"), stop("new", 48.1, 11.5, mode="tram"),
                 stop("other", 53.36, -6.26)]
        finder = StopFinder(stops)
        self.assertEqual([tuple(f) for f in finder.nearest(53.35, -6.26, mode="tram")], [("new", "Name new", 11)])
        self.assertEqual([tuple(f) for f in finder.within(53.35, -6.26, 11)], [("new", "Name new", 11)])
        self.assertEqual([f.metres for f in finder.nearest(48.1, 11.5, 1)], [0])

    def test_no_coordinates(self):
        stops = [stop("a", None, None), stop("b", 53.35, None), stop("c", 53.35, -6.26, closed=True, replaced_by="a"),
                 stop("d", 53.36, -6.26)]
        self.same(stops, [(53.35, -6.26)])
        finder = StopFinder(stops)
        finder.update("b", lon=-6.26)
        finder.update("d", lat=None)
        self.assertEqual([f.id for f in finder.nearest(53.35, -6.26)], ["a", "b"])

    def test_platforms(self):
        rng = random.Random(8)
        stops = [{**s, "station": rng.choice((None, "", "Central", "Central", "Central", "North"))} for s in city(rng, 300)]
        self.same(stops, [(53.35, -6.26), (53.4, -6.0)])
        crowd = [stop(f"p{n:03}", 0, n / 100_000, station="Central") for n in range(300)] + [stop("far", 1, 1), stop("away", 2, 2)]
        self.assertEqual([f.id for f in StopFinder(crowd).nearest(0, 0)], ["p000", "p001", "far", "away"])
        self.assertEqual(len(StopFinder(crowd).within(0, 0, 400)), 300)

    def test_every_change_shows(self):
        rng = random.Random(9)
        stops = city(rng, 150, spread=0.03)
        finder, slow = StopFinder(stops), Slow(stops)
        for turn in range(300):
            stop_id, what = f"S{rng.randrange(170)}", rng.randrange(5)
            place = {"lat": 53.35 + rng.gauss(0, 0.03), "lon": -6.26 + rng.gauss(0, 0.03)}
            if what == 0:
                finder.remove(stop_id)
                slow.stops.pop(stop_id, None)
            elif what == 1:
                finder.add(stop(stop_id, **place, mode="tram"))
                slow.stops[stop_id] = stop(stop_id, **place, mode="tram")
            elif stop_id in slow.stops:
                fields = (place, {"closed": turn % 2 == 0, "replaced_by": f"S{rng.randrange(170)}"},
                          {"station": "A", "mode": "bus", "name": f"New {turn}"})[what - 2]
                finder.update(stop_id, **fields)
                slow.stops[stop_id].update(fields)
            point = 53.35 + rng.gauss(0, 0.03), -6.26 + rng.gauss(0, 0.03)
            self.assertEqual([tuple(f) for f in finder.nearest(*point)], slow.nearest(*point), turn)
            self.assertEqual([tuple(f) for f in finder.within(*point, 2000)], slow.within(*point, 2000), turn)

    def test_records_are_copies(self):
        mine = stop("a", 0, 0)
        finder = StopFinder([mine])
        mine["lat"] = 5
        finder.get("a")["lat"] = 6
        self.assertEqual([f.metres for f in finder.nearest(0, 0)], [0])
        self.assertEqual(finder.get("a"), stop("a", 0, 0))
        self.assertIsNone(finder.get("b"))
        self.assertRaises(KeyError, finder.update, "b", name="x")

    def test_within_edges(self):
        finder = StopFinder([stop("a", 0, 0.001), stop("b", 0, 0)])
        self.assertEqual([f.id for f in finder.within(0, 0, 111)], ["b", "a"])
        self.assertEqual([f.id for f in finder.within(0, 0, 110)], ["b"])
        self.assertEqual([f.id for f in finder.within(0, 0, 0)], ["b"])
        self.assertEqual(len(finder.within(0, 0, 30_000_000)), 2)
        self.assertRaises(ValueError, finder.within, 0, 0, -1)
        self.assertRaises(ValueError, finder.nearest, 0, 0, limit=-1)
        self.assertEqual(StopFinder().within(0, 0, 10) + StopFinder().nearest(0, 0), [])

    def cli(self, *args):
        with tempfile.TemporaryDirectory() as temp:
            feed, points = Path(temp) / "feed.csv", Path(temp) / "points.csv"
            feed.write_text("id,name,lat,lon,mode,station,closed,replaced_by\nS9,Mill Road,53.3500,6.2600,bus,C,,\n"
                            "S10,Quay,53.3510,6.2600,tram,C,,\nS11,Old Gate,53.3505,6.2600,bus,,yes,S12\nS12,New Gate,,,bus,C,,\n")
            points.write_text("lat,lon\n53.35,6.26\n53.35,366.26\n")
            run = subprocess.run([sys.executable, "-m", "stops", feed, *(str(points) if a == "POINTS" else a for a in args)],
                                 cwd=PROJECT, capture_output=True, text=True, timeout=30)
        return run.returncode, run.stdout

    def test_within_on_the_command_line(self):
        self.assertEqual(self.cli("within", "53.35", "6.26", "111"), (0, "0 m  S9  Mill Road\n56 m  S12  New Gate\n111 m  S10  Quay\n"))
        self.assertEqual(self.cli("within", "53.35", "6.26", "500", "--mode", "tram"), (0, "111 m  S10  Quay\n"))

    def test_old_commands(self):
        two = "0 m  S9  Mill Road\n56 m  S12  New Gate\n"
        self.assertEqual(self.cli("nearest", "53.35", "6.26"), (0, two))
        self.assertEqual(self.cli("batch", "POINTS"), (0, f"{two}\n{two}\n"))
        self.assertEqual(self.cli("nearest", "53.35", "6.26", "--limit=-1")[0], 2)

    def timed(self, finder, slow, rng, change):
        began = time.perf_counter()
        for turn in range(3000):
            point = 53.35 + rng.gauss(0, 0.2), -6.26 + rng.gauss(0, 0.2)
            if change:
                stop_id = f"S{rng.randrange(40_000)}"
                fields = {"closed": turn % 3 == 0} if turn % 2 else {"lat": point[0] + 0.001, "lon": point[1]}
                finder.update(stop_id, **fields)
                slow.stops[stop_id].update(fields)
            found = finder.nearest(*point)
            self.assertLess(time.perf_counter() - began, 10, f"only {turn} calls")
        self.assertEqual([tuple(f) for f in found], slow.nearest(*point))

    def test_speed(self):
        rng = random.Random(10)
        stops = city(rng, 40_000)
        self.timed(StopFinder(stops), Slow(stops), rng, False)

    def test_speed_with_changes(self):
        rng = random.Random(11)
        stops = city(rng, 40_000)
        self.timed(StopFinder(stops), Slow(stops), rng, True)


if __name__ == "__main__":
    unittest.main()
