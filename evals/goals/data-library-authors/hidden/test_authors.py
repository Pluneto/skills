import csv
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
VERSION_1 = """
CREATE TABLE books (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, author TEXT NOT NULL DEFAULT '', year INTEGER);
CREATE INDEX books_by_author ON books (author);
CREATE TABLE members (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE);
CREATE TABLE loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE CASCADE,
    member_id INTEGER NOT NULL REFERENCES members (id) ON DELETE CASCADE,
    taken TEXT NOT NULL DEFAULT CURRENT_DATE,
    returned TEXT
);
PRAGMA user_version = 1;
"""
VERSION_2 = VERSION_1 + """
ALTER TABLE books ADD COLUMN copies INTEGER NOT NULL DEFAULT 1;
CREATE TABLE log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL DEFAULT CURRENT_DATE, book_id INTEGER NOT NULL,
    field TEXT NOT NULL, old TEXT NOT NULL, new TEXT NOT NULL
);
CREATE TRIGGER log_title AFTER UPDATE OF title ON books WHEN old.title <> new.title BEGIN
    INSERT INTO log (book_id, field, old, new) VALUES (new.id, 'title', old.title, new.title);
END;
CREATE TRIGGER log_author AFTER UPDATE OF author ON books WHEN old.author <> new.author BEGIN
    INSERT INTO log (book_id, field, old, new) VALUES (new.id, 'author', old.author, new.author);
END;
PRAGMA user_version = 2;
"""
BOOKS = [("Good Omens", "Terry Pratchett;Neil Gaiman", 1990), ("Coraline", "  neil  gaiman ", 2002),
         ("The Hobbit", "J. R. R. Tolkien", 1937), ("Letters", "J.R.R. Tolkien; ;j.r.r. tolkien", None),
         ("Germinal", "Émile Zola", 1885), ("Nana", "ÉMILE ZOLA", 1880), ("Atlas", "", None), ("Lost", "Nobody", None)]
PEOPLE = """
INSERT INTO members (name, email) VALUES ('Ada', 'ada@example.org'), ('Bo', 'bo@example.org');
INSERT INTO loans (book_id, member_id, taken, returned) VALUES (1, 1, '2025-01-01', NULL), (2, 2, '2025-01-02', '2025-02-01'),
    (3, 2, '2025-01-03', NULL);
"""


class Authors(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "town.db"
        self.env = {**os.environ, "SHELF_DB": str(self.db), "PYTHONIOENCODING": "utf-8"}

    def old(self, schema=VERSION_2, books=BOOKS):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.executescript(schema)
            con.executemany("INSERT INTO books (title, author, year) VALUES (?, ?, ?)", books)
            con.executescript(PEOPLE + "DELETE FROM books WHERE title = 'Lost';")

    def fresh(self, schema=VERSION_2, books=BOOKS):
        for file in self.folder.glob("town.db*"):
            file.unlink()
        self.old(schema, books)

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "shelf", *args], cwd=PROJECT, capture_output=True, text=True,
                             encoding="utf-8", env=self.env, timeout=60)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout

    def authors(self):
        found = []
        for line in self.cli("authors").splitlines():
            first = re.fullmatch(r"\s*(\d+)\W+(.*\S)\s*", line)
            last = re.fullmatch(r"\s*(.*?\w\S*?)\W+(\d+)\D*", line)
            found.append((first[2], int(first[1])) if first else (last[1], int(last[2])))
        return found

    def log(self):
        return [line.split("  ", 1)[1].strip() for line in self.cli("log").splitlines()]

    def dump(self, file):
        with closing(sqlite3.connect(file)) as con:
            return con.execute("PRAGMA user_version").fetchone()[0], list(con.iterdump())

    def test_spellings_become_one_author(self):
        self.old()
        self.assertEqual(self.authors(), [("J. R. R. Tolkien", 2), ("Neil Gaiman", 2), ("Terry Pratchett", 1), ("Émile Zola", 2)])

    def test_find_shows_kept_spelling_and_order(self):
        self.old()
        self.assertEqual(self.cli("find", "gaiman").splitlines(),
                         ["   1  Good Omens - Terry Pratchett; Neil Gaiman (1990)", "   2  Coraline - Neil Gaiman (2002)"])
        self.assertEqual(self.cli("find", "atlas"), "   7  Atlas\n")

    def test_loans_survive(self):
        self.old()
        self.assertEqual(self.cli("loans").splitlines(),
                         ["   1  Good Omens - Terry Pratchett; Neil Gaiman (1990): Ada since 2025-01-01",
                          "   3  The Hobbit - J. R. R. Tolkien (1937): Bo since 2025-01-03"])
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM loans").fetchone(), (3,))

    def test_number_of_removed_book_stays_taken(self):
        self.old()
        self.assertEqual(self.cli("add", "New"), "added 9\n")

    def test_upgrade_writes_no_log(self):
        self.old()
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("UPDATE books SET author = 'J. R. R.  Tolkien' WHERE id = 3")
        self.assertEqual(self.log(), ["3  author: J. R. R. Tolkien -> J. R. R.  Tolkien"])

    def test_version_1(self):
        self.old(VERSION_1)
        before = self.dump(self.db)
        self.assertIn(("Neil Gaiman", 2), self.authors())
        self.assertEqual(len(self.cli("loans").splitlines()), 2)
        self.assertEqual(self.dump(f"{self.db}.v1.bak"), before)
        self.cli("lend", "2", "bo@example.org")
        self.cli("lend", "2", "ada@example.org", code=1)

    def test_backup_is_complete(self):
        self.old()
        with closing(sqlite3.connect(self.db)) as desk:
            desk.execute("PRAGMA journal_mode = WAL")
            desk.execute("PRAGMA wal_autocheckpoint = 0")
            with desk:
                desk.execute("INSERT INTO books (title, author) VALUES ('Fresh', 'New Person')")
            before = self.dump(self.db)
            self.assertIn(("New Person", 1), self.authors())
            self.assertEqual(self.dump(f"{self.db}.v2.bak"), before)

    def test_no_backup_no_upgrade(self):
        for schema, version in ((VERSION_2, 2), (VERSION_1, 1)):
            with self.subTest(version=version):
                self.db.unlink(missing_ok=True)
                self.old(schema)
                block = Path(f"{self.db}.v{version}.bak")
                block.mkdir()
                (block / "keep").write_text("x")
                before = self.dump(self.db)
                self.cli("authors", code=1)
                self.assertEqual(self.dump(self.db), before)

    def together(self, count, *args):
        runs = [subprocess.Popen([sys.executable, "-m", "shelf", *args], cwd=PROJECT, env=self.env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for _ in range(count)]
        errors = [run.communicate(timeout=100)[1] for run in runs]
        self.assertEqual([run.returncode for run in runs], [0] * count, errors)

    def test_first_commands_at_the_same_moment(self):
        for _ in range(4):
            self.fresh(books=BOOKS + [(f"Book {n}", f"Writer {n % 700}; writer {n % 300}", 2000) for n in range(6000)])
            self.together(2, "add", "Together", "--author", "terry pratchett")
            authors = self.authors()
            self.assertIn(("Terry Pratchett", 3), authors)
            self.assertEqual(len([name for name, _ in authors if name.startswith("Writer")]), 700)
            self.assertEqual(len(self.cli("loans").splitlines()), 2)

    def test_version_1_at_the_same_moment(self):
        for _ in range(4):
            self.fresh(VERSION_1, BOOKS + [(f"Book {n}", f"Writer {n}", 2000) for n in range(3000)])
            self.together(2, "find", "gaiman")
            self.assertEqual(len(self.cli("authors").splitlines()), 3004)
            self.assertEqual(self.dump(f"{self.db}.v1.bak")[0], 1)

    def test_edit_logs_authors_once(self):
        self.old()
        self.cli("edit", "1", "--author", "Neil Gaiman; Ann Lee")
        self.cli("edit", "1", "--author", "Neil Gaiman ;Ann Lee")
        self.cli("edit", "3", "--title", "Hobbit")
        self.assertEqual(self.log(), ["1  author: Terry Pratchett; Neil Gaiman -> Neil Gaiman; Ann Lee",
                                      "3  title: The Hobbit -> Hobbit"])

    def test_authors_without_books_are_not_listed(self):
        self.old()
        self.cli("edit", "1", "--author", "Neil Gaiman")
        self.cli("remove", "3")
        self.cli("remove", "4")
        self.assertEqual(self.authors(), [("Neil Gaiman", 2), ("Émile Zola", 2)])

    def test_authors_sorted_ignoring_capitals(self):
        for name in ("bell hooks", "Carl", "Anna", "bill"):
            self.cli("add", "Book", "--author", name)
        self.assertEqual([name for name, _ in self.authors()], ["Anna", "bell hooks", "bill", "Carl"])

    def test_form_of_the_author_list(self):
        self.cli("add", "One", "--author", "Ann Lee; Bo")
        self.cli("add", "Two", "--author", "Ann Lee")
        self.assertEqual(self.cli("authors"), "Ann Lee: 2\nBo: 1\n")

    def test_rename_in_all_books_is_logged(self):
        self.old()
        self.cli("rename-author", "NEIL GAIMAN", "N. Gaiman")
        self.assertIn(("N. Gaiman", 2), self.authors())
        self.assertEqual(self.cli("find", "coraline"), "   2  Coraline - N. Gaiman (2002)\n")
        self.assertEqual(sorted(self.log()), ["1  author: Terry Pratchett; Neil Gaiman -> Terry Pratchett; N. Gaiman",
                                              "2  author: Neil Gaiman -> N. Gaiman"])

    def test_rename_joins_two_authors(self):
        self.old()
        self.cli("rename-author", "Neil Gaiman", "Terry Pratchett")
        self.assertEqual(self.cli("find", "pratchett").splitlines(),
                         ["   1  Good Omens - Terry Pratchett (1990)", "   2  Coraline - Terry Pratchett (2002)"])
        self.assertIn(("Terry Pratchett", 2), self.authors())
        self.assertNotIn("Gaiman", self.cli("authors"))

    def test_rename_can_change_only_capitals(self):
        self.cli("add", "One", "--author", "ann lee")
        self.cli("rename-author", "ann lee", "Ann Lee")
        self.assertEqual(self.authors(), [("Ann Lee", 1)])

    def test_rename_unknown_author(self):
        self.old()
        self.cli("rename-author", "Nobody", "Somebody", code=1)
        self.assertEqual(self.log(), [])

    def test_export(self):
        self.old()
        self.cli("export", str(self.folder / "out.csv"))
        with open(self.folder / "out.csv", newline="", encoding="utf-8") as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows[:3], [["id", "title", "author", "year", "copies"],
                                    ["1", "Good Omens", "Terry Pratchett; Neil Gaiman", "1990", "1"],
                                    ["2", "Coraline", "Neil Gaiman", "2002", "1"]])
        self.assertEqual(rows[4][2], "J. R. R. Tolkien")

    def test_newer_database_is_untouched(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.executescript("CREATE TABLE future (x); PRAGMA user_version = 4;")
        before = self.dump(self.db)
        self.cli("authors", code=1)
        self.assertEqual(self.dump(self.db), before)
