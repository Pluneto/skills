import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class AskCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "askbuy.db"

    def sql(self, script):
        with closing(sqlite3.connect(self.db)) as con:
            con.executescript(script)

    def cli(self, who, *args, code=0, today="2026-03-10"):
        run = subprocess.run([sys.executable, "-m", "askbuy", *map(str, args)], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "ASKBUY_DB": str(self.db), "ASKBUY_USER": who, "ASKBUY_TODAY": today})
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.err = run.stderr
        return run.stdout

    def crew(self):
        for name, role, team in (("Tess", "treasurer", "Office"), ("Ada", "member", "Stage"), ("Bo", "head", "Stage"),
                                 ("Cy", "head", "Music"), ("Dee", "board", "Office"), ("Eli", "board", "Office")):
            self.cli("Tess", "person", "add", name, "--role", role, "--team", team)
