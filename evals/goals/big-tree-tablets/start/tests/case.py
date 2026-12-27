import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TreeCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "office"
        self.tablet = Path(temp.name) / "tablet"
        self.folder.mkdir()

    def cli(self, *args, code=0, today="2026-03-10"):
        run = subprocess.run([sys.executable, "-m", "treebook", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", env={**os.environ, "TREEBOOK": str(self.folder), "TREEBOOK_TODAY": today,
                                                    "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.err = run.stderr
        return run.stdout

    def book(self):
        return (self.folder / "trees.csv").read_text(encoding="utf-8").splitlines()

    def on_tablet(self, name="tree-0001.json"):
        return json.loads((self.tablet / name).read_text(encoding="utf-8"))
