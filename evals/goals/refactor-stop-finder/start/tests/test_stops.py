import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from stops import Found, StopFinder
from stops.cli import main

FEED = """id,name,lat,lon,mode,station,closed,replaced_by
S9,Mill Road,53.3500,-6.2600,bus,,,
S10,Quay,53.3510,-6.2600,tram,,,
S11,Old Gate,53.3505,-6.2600,bus,,yes,S12
S12,New Gate,53.3600,-6.2600,bus,,,
S13,Depot,,,bus,,,
"""


def stop(stop_id, lat, lon, **more):
    return {"id": stop_id, "name": stop_id, "lat": lat, "lon": lon, "mode": "bus", **more}


class Stops(unittest.TestCase):
    def test_order_and_distance(self):
        finder = StopFinder([stop("b", 0, 0.002), stop("a", 0, 0.001), stop("c", 0, -0.001)])
        self.assertEqual(finder.nearest(0, 0), [Found("a", "a", 111), Found("c", "c", 111), Found("b", "b", 222)])

    def test_replacement_has_the_distance_of_the_closed_stop(self):
        finder = StopFinder([stop("a", 0, 0.001, closed=True, replaced_by="b"), stop("b", 0, 0.5)])
        self.assertEqual(finder.nearest(0, 0), [Found("b", "b", 111)])

    def test_two_platforms_per_station(self):
        finder = StopFinder([stop(f"p{n}", 0, n / 1000, station="Central") for n in range(4)] + [stop("x", 0, 1)])
        self.assertEqual([f.id for f in finder.nearest(0, 0, limit=3)], ["p0", "p1", "x"])

    def test_mode_and_limit(self):
        finder = StopFinder([stop(f"s{n}", 0, n / 1000, mode=("bus", "tram")[n % 2]) for n in range(20)])
        self.assertEqual([f.id for f in finder.nearest(0, 0, limit=2, mode="tram")], ["s1", "s3"])
        self.assertEqual(len(finder.nearest(0, 0)), 5)
        self.assertEqual(len(finder.nearest(0, 0, limit=0)), 20)
        self.assertRaises(ValueError, finder.nearest, 0, 0, -1)

    def test_changes(self):
        finder = StopFinder([stop("a", 0, 0)])
        finder.update("a", lat=1)
        finder.add(stop("b", 0, 0))
        self.assertEqual([f.id for f in finder.nearest(0, 0)], ["b", "a"])
        finder.remove("b")
        finder.remove("b")
        self.assertEqual([f.id for f in finder.nearest(0, 0)], ["a"])
        self.assertRaises(KeyError, finder.update, "b", lat=1)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as temp:
            feed, points = Path(temp) / "feed.csv", Path(temp) / "points.csv"
            feed.write_text(FEED)
            points.write_text("lat,lon\n53.35,-6.26\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main([str(feed), "nearest", "53.35", "-6.26", "--limit", "2"]), 0)
                self.assertEqual(main([str(feed), "batch", str(points)]), 0)
        self.assertEqual(out.getvalue(), "0 m  S9  Mill Road\n56 m  S12  New Gate\n"
                                         "0 m  S9  Mill Road\n56 m  S12  New Gate\n111 m  S10  Quay\n\n")


if __name__ == "__main__":
    unittest.main()
