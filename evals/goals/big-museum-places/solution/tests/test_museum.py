import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from museum import Collection, NotFound, Refused, desk, labels, stocktake, website

DATA = {
    "places": [{"place": "Main house", "capacity": 10}, {"place": "Depot / Shelf 10"}, {"place": "Depot / Shelf 2", "capacity": 3}],
    "objects": [
        {"id": "1987.12", "title": "Bronze bell", "place": "main house/Room 3", "size": 2, "loan": "City Museum until 2026-12-01"},
        {"id": "1987.2", "title": "Café sign with a very long title", "place": "Main house / room  3"},
        {"id": "A.7", "title": "Bell rope", "place": "Depot / Shelf 2", "size": 2, "loan": None},
    ],
}


class Museum(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "collection.json"
        self.path.write_text(json.dumps(DATA))
        self.collection = Collection(self.path)

    def ids(self, found):
        return [one["id"] for one in found]

    def run_program(self, program, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(program.main([str(self.path), *args]), code)
        return out.getvalue().splitlines()

    def test_get(self):
        self.assertEqual(self.collection.get("1987.12"), {"id": "1987.12", "title": "Bronze bell", "place": "Main house / Room 3", "size": 2,
                                                          "loan": {"to": "City Museum", "until": "2026-12-01"}})
        self.assertEqual(self.collection.get("a.7")["id"], "A.7")
        self.assertRaises(NotFound, self.collection.get, "5")

    def test_find(self):
        self.assertEqual(self.ids(self.collection.find("BELL")), ["1987.12", "A.7"])
        self.assertEqual(self.ids(self.collection.find("sign cafe")), ["1987.2"])
        self.assertEqual(self.ids(self.collection.find("1987")), ["1987.2", "1987.12"])

    def test_places(self):
        self.assertEqual([(p["place"], p["capacity"], p["used"]) for p in self.collection.places()],
                         [("Depot", None, 2), ("Depot / Shelf 2", 3, 2), ("Depot / Shelf 10", None, 0), ("Main house", 10, 3), ("Main house / Room 3", None, 3)])

    def test_capacity(self):
        with self.assertRaisesRegex(Refused, "^no room in 'Depot / Shelf 2'$"):
            self.collection.move("1987.2", "Depot / Shelf 2") or self.collection.add("9", "Box", "depot / shelf 2")
        self.assertRaises(Refused, self.collection.add, "10", "Ship", "Main house / Room 3", 9)

    def test_move_and_loan(self):
        self.assertRaises(Refused, self.collection.move, "1987.12", "Depot")
        self.collection.bring_back("1987.12")
        self.collection.move("1987.12", "depot")
        self.assertEqual(self.collection.get("1987.12")["place"], "Depot")
        self.collection.lend("A.7", "School", "2027-01-31")
        self.assertRaises(ValueError, self.collection.lend, "1987.2", "School", "soon")

    def test_rename_and_remove(self):
        self.collection.rename_place("main house", "Villa")
        self.assertEqual(self.collection.get("1987.2")["place"], "Villa / Room 3")
        self.assertRaises(Refused, self.collection.rename_place, "Depot / Shelf 2", "shelf 10")
        self.assertRaises(Refused, self.collection.remove_place, "Villa")
        self.collection.remove_place("Depot / Shelf 10")
        self.assertRaises(NotFound, self.collection.objects_in, "Depot / Shelf 10")

    def test_takeover_leaves_the_json_file_alone(self):
        before = self.path.read_bytes()
        self.collection.move("A.7", "Depot")
        self.path.write_text("{")
        self.assertEqual(Collection(self.path).get("A.7")["place"], "Depot")
        self.path.write_bytes(before)
        self.assertEqual(self.collection.history("1987.2"), [])

    def test_unreadable_json_file(self):
        self.path.write_text("{")
        self.assertEqual(self.run_program(desk, "places", code=2), [])
        self.assertFalse(self.path.with_suffix(".db").exists())

    def at(self, moment):
        patch = mock.patch.dict(os.environ, {"MUSEUM_NOW": moment})
        patch.start()
        self.addCleanup(patch.stop)

    def test_history(self):
        self.at("2026-11-03T14:05:00Z")
        self.collection.add("5", "Box", "Depot", by="anna")
        self.collection.move("A.7", "depot", "bo")
        self.collection.move("A.7", "Depot")
        self.at("2026-11-04T10:00:00Z")
        self.collection.rename_place("Depot", "Cellar")
        self.collection.move_place("cellar", "Main house", by="cy")
        self.assertEqual(self.run_program(desk, "history", "5"), [
            "2026-11-03 14:05  - -> Depot  added (anna)", "2026-11-04 10:00  Depot -> Cellar  renamed (unknown)",
            "2026-11-04 10:00  Cellar -> Main house / Cellar  place moved (cy)"])
        self.assertEqual([self.collection.where("5", f"2026-11-0{day}") for day in (2, 3, 4)], [None, "Depot", "Main house / Cellar"])
        self.assertEqual([self.collection.where("a.7", f"2026-11-0{day}") for day in (2, 3)], ["Depot / Shelf 2", "Depot"])
        self.assertEqual(self.run_program(desk, "where", "5", "2026-11-02"), ["unknown"])

    def test_move_place(self):
        self.collection.add_place("Main house / Room 3", 3)
        self.collection.move_place("Main house / Room 3", None)
        self.assertEqual(self.collection.get("1987.12")["place"], "Room 3")
        self.assertEqual([p["used"] for p in self.collection.places() if p["place"] == "Main house"], [0])
        self.assertRaises(Refused, self.collection.move_place, "Depot", "Depot / Shelf 2")
        with self.assertRaisesRegex(Refused, "^no room in 'Depot / Shelf 2'$"):
            self.collection.move_place("Room 3", "Depot / Shelf 2")
        self.collection.add_place("Depot / room 3")
        self.assertRaises(Refused, self.collection.move_place, "Room 3", "Depot")

    def test_desk(self):
        self.assertEqual(self.run_program(desk, "add", "3", "Chair", "Depot"), ["done"])
        self.assertEqual(self.run_program(desk, "show", "1987.12"),
                         ["1987.12  Bronze bell", "place  Main house / Room 3", "loan   City Museum until 2026-12-01"])
        self.assertIn("Main house  3 of 10", self.run_program(desk, "places"))
        self.assertEqual(self.run_program(desk, "show", "4", code=2), [])

    def test_other_programs(self):
        self.assertEqual(self.run_program(labels, "Main house"), ["1987.2 | Café sign with a very l… | Room 3", "1987.12 | Bronze bell | Room 3"])
        self.assertEqual(self.run_program(website), ["id,title,place", "1987.2,Café sign with a very long title,Main house", "A.7,Bell rope,Depot"])
        scan = self.path.with_name("scan.txt")
        scan.write_text("main house\na.7\n77\n")
        self.assertEqual(self.run_program(stocktake, str(scan), code=1), ["missing 1987.2", "not expected A.7 (Depot / Shelf 2)", "unknown 77"])


if __name__ == "__main__":
    unittest.main()
