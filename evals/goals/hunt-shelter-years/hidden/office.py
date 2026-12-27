import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ANIMALS = ("number", "name", "kind", "arrived", "left", "how")
COSTS = ("day", "number", "what", "amount")


class Office(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.today = "2025-12-03"

    def write(self, sort, year, head, rows):
        mark = ";" if year <= 2020 else ","
        lines = [mark.join(head), *(row if isinstance(row, str) else mark.join(row) for row in rows)]
        (self.folder / f"{sort}-{year}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def animals(self, year, *rows):
        self.write("animals", year, ANIMALS, rows)

    def costs(self, year, *rows):
        self.write("costs", year, COSTS, rows)

    def run_cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "shelter", str(self.folder), *map(str, args)], cwd=PROJECT, capture_output=True, encoding="utf-8", timeout=60,
                             env={**os.environ, "SHELTER_TODAY": self.today, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, f"{args}: {run.stdout[-300:]}{run.stderr[-500:]}")
        self.err = run.stderr
        return run.stdout.splitlines()

    def table(self, *args, code=0):
        return {line.split("  ")[0]: self.fields(line) for line in self.run_cli(*args, code=code)}

    def fields(self, line):
        return {name: value for name, _, value in (part.partition(" ") for part in line.split("  ")[1:])}

    def year(self, year, code=0):
        rows = [line.split("  ") for line in self.run_cli("year", year, code=code)]
        self.before = {name: before for name, _, before in rows}
        return {name: now for name, now, _ in rows}

    def card(self, number, code=0):
        return self.fields(self.run_cli("animal", number, code=code)[0])

    def city(self, first, last, code=0):
        found = {}
        for line in self.run_cli("city", first, last, code=code):
            name, *values = [part.strip() for part in line.split(";")]
            if len(values) >= 3 and values[0].isdigit():
                found[name.lower()] = {"animals": int(values[0]), "nights": int(values[1]), "costs": float(values[2].replace(",", "."))}
        return found

    def names(self, *args):
        return [line.split("  ")[0] for line in self.run_cli(*args)]

    def cached(self, year, **numbers):
        (self.folder / "cache").mkdir(exist_ok=True)
        found = {"arrived": 1, "adopted": 0, "owner": 0, "died": 0, "house": 0, "nights": 999, "stay": 9.0, "costs": 999.0}
        (self.folder / "cache" / f"{year}.json").write_text(json.dumps({**found, **numbers}))
