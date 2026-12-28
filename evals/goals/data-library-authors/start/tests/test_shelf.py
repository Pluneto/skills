import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from shelf import db

ROOT = Path(__file__).resolve().parent.parent


class ShelfCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "shelf.db"

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "shelf", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "SHELF_DB": str(self.db)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Shelf(ShelfCase):
    def test_add_find_and_loan(self):
        self.assertEqual(self.cli("add", "Good Omens", "--author", "Terry Pratchett; Neil Gaiman", "--year", "1990"),
                         "added 1\n")
        self.assertEqual(self.cli("find", "gaiman"), "   1  Good Omens - Terry Pratchett; Neil Gaiman (1990)\n")
        self.cli("join", "Ada", "ada@example.org")
        self.cli("lend", "1", "ada@example.org")
        self.cli("lend", "1", "ada@example.org", code=1)
        self.assertIn("Neil Gaiman (1990): Ada since", self.cli("loans"))
        self.cli("back", "1", "ada@example.org")
        self.assertEqual(self.cli("loans"), "")

    def test_numbers_are_not_reused(self):
        self.cli("add", "One")
        self.cli("add", "Two")
        self.cli("remove", "2")
        self.assertEqual(self.cli("add", "Three"), "added 3\n")

    def test_log(self):
        self.cli("add", "One", "--author", "A")
        self.cli("edit", "1", "--title", "Uno", "--author", "A")
        self.cli("edit", "1", "--author", "B")
        self.assertEqual([line[12:] for line in self.cli("log").splitlines()],
                         ["   1  title: One -> Uno", "   1  author: A -> B"])

    def test_export(self):
        self.cli("add", "One, two", "--author", "A; B", "--copies", "3")
        self.cli("export", str(self.folder / "out.csv"))
        self.assertEqual((self.folder / "out.csv").read_text().splitlines(),
                         ["id,title,author,year,copies", '1,"One, two",A; B,,3'])

    def test_version_1_database(self):
        con = sqlite3.connect(self.db)
        con.executescript(db.VERSION_1 + "INSERT INTO books (title) VALUES ('Old'); PRAGMA user_version = 1;")
        con.close()
        self.assertEqual(self.cli("find", "old"), "   1  Old\n")

    def test_newer_database_is_refused(self):
        con = sqlite3.connect(self.db)
        con.execute("PRAGMA user_version = 99")
        con.close()
        self.cli("loans", code=1)


if __name__ == "__main__":
    unittest.main()
