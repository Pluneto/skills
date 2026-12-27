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

    def test_authors(self):
        self.cli("add", "One", "--author", "Ann Lee;Bo; ann  lee")
        self.cli("add", "Two", "--author", "ANN LEE")
        self.assertEqual(self.cli("authors"), "Ann Lee: 2\nBo: 1\n")
        self.cli("rename-author", "bo", "Ann Lee")
        self.assertEqual(self.cli("authors"), "Ann Lee: 2\n")
        self.assertEqual(self.cli("log")[12:], "   1  author: Ann Lee; Bo -> Ann Lee\n")
        self.cli("rename-author", "bo", "Bob", code=1)


class Upgrade(ShelfCase):
    def setUp(self):
        super().setUp()
        con = sqlite3.connect(self.db)
        con.executescript(db.VERSION_1 + db.VERSION_2 + """
            INSERT INTO books (title, author) VALUES ('One', 'Ann Lee;Bo'), ('Two', ' bo ; ;ann lee'), ('Three', '');
            INSERT INTO members (name, email) VALUES ('Ada', 'ada@example.org');
            INSERT INTO loans (book_id, member_id) VALUES (2, 1);
            DELETE FROM books WHERE id = 3;
            PRAGMA user_version = 2;""")
        con.close()

    def test_everything_is_kept(self):
        self.assertIn("   2  Two - Bo; Ann Lee: Ada since", self.cli("loans"))
        self.assertEqual(self.cli("add", "Four"), "added 4\n")
        self.assertEqual(self.cli("log"), "")
        con = sqlite3.connect(f"{self.db}.v2.bak")
        self.assertEqual(con.execute("SELECT author FROM books ORDER BY id").fetchall(), [("Ann Lee;Bo",), (" bo ; ;ann lee",)])
        con.close()

    def test_no_backup_no_upgrade(self):
        Path(f"{self.db}.v2.bak").mkdir()
        self.cli("authors", code=1)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone(), (2,))
        con.close()

    def test_two_at_once(self):
        runs = [subprocess.Popen([sys.executable, "-m", "shelf", "add", "New"], cwd=ROOT, stdout=subprocess.DEVNULL,
                                 env={**os.environ, "SHELF_DB": str(self.db)}) for _ in range(6)]
        self.assertEqual([run.wait() for run in runs], [0] * 6)
        self.assertEqual(self.cli("authors"), "Ann Lee: 2\nBo: 2\n")


if __name__ == "__main__":
    unittest.main()
