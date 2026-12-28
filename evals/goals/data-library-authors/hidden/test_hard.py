import csv
import os
import re
import resource
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
FAILED = '"If that can\'t be done, don\'t upgrade, and exit 1. A failed upgrade must leave the database as it was."'
SCHEMA = """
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


class UpgradeUnderPressure(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "town.db"
        self.backup = Path(f"{self.db}.v2.bak")

    def old(self, *books, more=0):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.executescript(SCHEMA)
            con.executemany("INSERT INTO books (title, author, copies) VALUES (?, ?, 2)",
                            [*books, *((f"Book {n}", f"Writer {n}; writer {n + 1}") for n in range(more))])
            con.executescript("INSERT INTO members (name, email) VALUES ('Ada', 'ada@example.org');"
                              "INSERT INTO loans (book_id, member_id, taken) VALUES (1, 1, '2025-01-01'), (2, 1, '2025-01-02');"
                              "INSERT INTO log (book_id, field, old, new) VALUES (1, 'title', 'Uno', 'One');")

    def start(self, *args, limit=None):
        def limited():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        return subprocess.Popen([sys.executable, "-m", "shelf", *args], cwd=PROJECT, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8", preexec_fn=limited if limit else None,
                                env={**os.environ, "SHELF_DB": str(self.db), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})

    def cli(self, *args, code=0, msg=""):
        run = self.start(*args)
        out, err = run.communicate(timeout=60)
        self.assertEqual(run.returncode, code, f"{msg}\n{out}{err}")
        return out

    def dump(self, file):
        with closing(sqlite3.connect(file)) as con:
            return con.execute("PRAGMA user_version").fetchone()[0], list(con.iterdump())

    def log(self):
        return [line.split("  ", 1)[1].strip() for line in self.cli("log").splitlines()]

    def test_card_that_fills_up_during_the_upgrade(self):
        self.old(("One", "A"), ("Two", "B"), more=3000)
        before = self.dump(self.db)
        whole = self.folder / "whole.db"
        shutil.copy(self.db, whole)
        size = whole.stat().st_size
        failed = 0
        for part in (0.5, 0.9, 1.02, 1.1, 1.2, 1.35):
            for file in self.folder.glob("town.db*"):
                file.unlink()
            shutil.copy(whole, self.db)
            run = self.start("find", "One", limit=int(size * part))
            run.communicate(timeout=60)
            if run.returncode:
                failed += 1
                self.assertEqual(run.returncode, 1, FAILED)
                self.assertTrue(self.dump(self.db) == before, FAILED)
            else:
                self.assertTrue(self.dump(self.backup) == before, '"save a complete copy of the database"')
        self.assertGreater(failed, 0)

    def test_upgrade_killed_at_any_moment(self):
        self.old(("One", "A"), ("Two", "B"), more=6000)
        before = self.dump(self.db)
        whole = self.folder / "whole.db"
        shutil.copy(self.db, whole)
        begin = time.monotonic()
        self.cli("find", "One")
        length = time.monotonic() - begin
        for part in range(1, 10):
            for file in self.folder.glob("town.db*"):
                file.unlink()
            shutil.copy(whole, self.db)
            run = self.start("find", "One")
            time.sleep(length * (0.1 + part / 10))
            run.kill()
            run.communicate()
            if self.dump(self.db)[0] == 2:
                self.assertTrue(self.dump(self.db) == before, FAILED)
            self.assertEqual(len(self.cli("loans", msg=FAILED).splitlines()), 2, FAILED)
            self.assertTrue(self.dump(self.backup) == before, '"Before upgrading, save a complete copy of the database"')

    def test_backup_can_take_the_place_of_the_database(self):
        self.old(("One", "ann lee;Bo"), ("Two", "Ann Lee"))
        shown = [self.cli(name) for name in ("loans", "log", "authors")]
        self.cli("rename-author", "Bo", "Cy")
        kept = self.folder / "kept"
        shutil.copy(self.backup, kept)
        for file in self.folder.glob("town.db*"):
            file.unlink()
        shutil.copy(kept, self.db)
        self.assertEqual([self.cli(name) for name in ("loans", "log", "authors")], shown, '"save a complete copy of the database"')

    def test_edits_at_the_same_moment_are_logged_one_after_the_other(self):
        rule = '"every change of the title or the authors of a book is in it, ... with the old and the new value" and "Both must work."'
        self.old(("One", "Start"), ("Two", "B"))
        self.cli("find", "One")
        for turn in range(12):
            runs = [self.start("edit", "1", "--author", f"Writer {turn} {n}") for n in range(2)]
            errors = [run.communicate(timeout=60)[1] for run in runs]
            self.assertEqual([run.returncode for run in runs], [0] * 2, f"{rule} {errors}")
        value, changes = "Start", [line.split("author: ")[1].split(" -> ") for line in self.log() if "author: " in line]
        self.assertEqual(len(changes), 24, rule)
        for old, new in changes:
            self.assertEqual(old, value, rule)
            value = new

    def test_loans_still_go_with_their_book(self):
        self.old(("One", "A"), ("Two", "B"))
        self.cli("lend", "1", "ada@example.org")
        self.cli("lend", "1", "ada@example.org", code=1)
        self.cli("remove", "1", msg='"Removing a book or a member removes their loans."')
        self.assertEqual(len(self.cli("loans").splitlines()), 1)
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("SELECT book_id FROM loans").fetchall(), [(2,)],
                             '"Removing a book or a member removes their loans."')

    def test_one_log_row_for_each_book_and_field(self):
        rule = '"one row for each book and field, with the old and the new value ... neither is saving the same value again"'
        self.old(("One", "Ann Lee;Bo"), ("Two", "Bo"))
        self.cli("edit", "1", "--title", "Eins", "--author", "Ann Lee")
        self.cli("edit", "2", "--title", "Two", "--author", " Bo ")
        self.cli("rename-author", "bo", "Bo")
        self.assertEqual(sorted(self.log()[1:]), ["1  author: Ann Lee; Bo -> Ann Lee", "1  title: One -> Eins"], rule)

    def test_same_author_however_it_is_typed(self):
        rule = '"Names that differ only in capitals or spacing are one author."'
        self.old(("One", "J. R. R. Tolkien"), ("Two", "B"))
        self.cli("add", "Three", "--author", "b; j.r.r. TOLKIEN;J.R.R.Tolkien")
        self.cli("edit", "2", "--author", "J.R.R.\tTolkien")
        self.cli("export", str(self.folder / "out.csv"))
        with open(self.folder / "out.csv", newline="", encoding="utf-8") as file:
            self.assertEqual([row["author"].replace("b;", "B;") for row in csv.DictReader(file)][1:], ["J. R. R. Tolkien", "B; J. R. R. Tolkien"], rule)
        self.cli("rename-author", "j.r.r.tolkien", "Tolkien", msg=rule)
        self.assertEqual(self.cli("find", "J. R."), "", rule)

    def test_author_whose_books_are_gone(self):
        self.old(("One", "Gone"), ("Two", "Bo"))
        self.cli("remove", "1")
        self.assertIsNone(re.search("Gone", self.cli("authors")), '"one line per author who has a book"')
        self.cli("add", "Three", "--author", "Cy")
        self.cli("rename-author", "Cy", "Gone", msg='"renames in all books"')
        self.assertIn("Three - Gone", self.cli("find", "three"), '"renames in all books"')
