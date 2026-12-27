import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from museum import Collection, Refused

NOON = "2026-11-03T12:00:00Z"
DATA = {
    "places": [{"place": "Main house", "capacity": 20}, {"place": "Main house / Room 3", "capacity": 10}, {"place": "Depot"},
               {"place": "Depot / Shelf 10"}, {"place": "Depot / Shelf 2", "capacity": 4}],
    "objects": [
        {"id": "1987.12", "title": "Bronze bell", "place": "main house/Room  3 / Case B", "size": 2, "loan": "City Museum until 2026-12-01"},
        {"id": "1987.2", "title": "Café sign", "place": "Main house / room 3"},
        {"id": "A.7", "title": "Bell rope", "place": "Depot / Shelf 2", "size": 2, "loan": None},
        {"id": "A.8", "title": "Oak chest", "place": "Depot", "size": 5, "loan": {"to": "School", "until": "2027-01-31"}},
    ],
}


class House(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "collection.json"
        self.fill(DATA)
        self.addCleanup(os.environ.pop, "MUSEUM_NOW", None)
        os.environ["MUSEUM_NOW"] = NOON

    def fill(self, data):
        self.path.write_text(json.dumps(data))

    def at(self, moment):
        os.environ["MUSEUM_NOW"] = moment
        return self.open()

    def open(self):
        return Collection(str(self.path))

    def start(self, program, *args):
        return subprocess.Popen([sys.executable, "-m", f"museum.{program}", str(self.path), *map(str, args)], cwd=PROJECT, encoding="utf-8",
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def end(self, process, code=0):
        out, err = process.communicate(timeout=120)
        if code is not None:
            self.assertEqual(process.returncode, code, err[-500:])
        self.err = err
        return out.splitlines()

    def run_program(self, program, *args, code=0):
        return self.end(self.start(program, *args), code)

    def places(self):
        return {p["place"]: (p["capacity"], p["used"]) for p in self.open().places()}

    def place(self, object_id):
        return self.open().get(object_id)["place"]

    def changes(self, object_id):
        return [(one["from"], one["to"], one["why"]) for one in self.open().history(object_id)]

    def everything(self):
        collection = self.open()
        return self.places(), {n: (collection.get(n), collection.history(n)) for n in ("1987.12", "1987.2", "A.7", "A.8")}

    def refused(self, *call):
        with self.assertRaises(Refused) as caught:
            call[0](*call[1:])
        return str(caught.exception)
