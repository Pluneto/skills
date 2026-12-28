import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mailer import lists, queue, readers
from mailer.database import connect
from mailer.worker import work

GATEWAY = """#!/bin/sh
cat > "$(dirname "$0")/last"
echo "$1" >> "$(dirname "$0")/log"
case "$1" in later*) exit 75;; no*) exit 69;; esac
"""


class Mailer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        gateway = self.folder / "gateway"
        gateway.write_text(GATEWAY)
        gateway.chmod(0o755)
        patch = mock.patch.dict(os.environ, {"MAILER_GATEWAY": str(gateway), "MAILER_CLOCK": str(self.folder / "clock")})
        patch.start()
        self.addCleanup(patch.stop)
        self.at("2026-11-03T12:00:00Z")
        self.db = connect(self.folder / "mailer.db")
        self.addCleanup(self.db.close)

    def at(self, moment):
        (self.folder / "clock").write_text(moment)

    def log(self):
        path = self.folder / "log"
        return path.read_text().splitlines() if path.exists() else []

    def subscribe(self, *emails):
        for email in emails:
            readers.subscribe(self.db, email, "Ann Lee")

    def test_newsletter_goes_to_all_readers(self):
        self.subscribe("ann@example.org", "bo@example.org", "cy@example.org")
        readers.unsubscribe(self.db, "bo@example.org")
        self.assertEqual(queue.newsletter(self.db, "News", "Hello"), (1, 2))
        self.assertEqual(work(self.db), (2, 0, 0))
        self.assertEqual(self.log(), ["ann@example.org", "cy@example.org"])
        self.assertEqual((self.folder / "last").read_text(), "Subject: News\n\nDear Ann,\n\nHello")
        self.assertEqual(queue.status(self.db, 1), "1  News  sent 2  waiting 0  failed 0  skipped 0  finished")

    def test_refused_and_later(self):
        self.subscribe("later@example.org", "no@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.assertEqual(work(self.db), (0, 1, 1))
        self.assertEqual(queue.failures(self.db, 1), ["no@example.org  refused (69)"])
        for moment in ("12:04", "12:05", "12:34", "12:35", "14:34", "14:35"):
            self.at(f"2026-11-03T{moment}:00Z")
            work(self.db)
        self.assertEqual(len(self.log()), 5)
        self.assertIn("later@example.org  gave up", queue.failures(self.db, 1))

    def test_limit(self):
        self.db.execute("INSERT INTO settings VALUES ('limit', '2')")
        self.subscribe("a@example.org", "b@example.org", "c@example.org")
        for _ in range(2):
            queue.newsletter(self.db, "News", "Hello")
        work(self.db)
        self.assertEqual(len(self.log()), 2)
        self.assertEqual(queue.usage(self.db, "2026-11-03"), "2026-11-03  2 of 2")

    def test_night(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.at("2026-11-03T23:00:00Z")
        self.assertEqual(work(self.db), (0, 1, 0))

    def test_planned(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello", "2026-11-05 12:00")
        self.assertTrue(queue.status(self.db, 1).endswith("planned"))
        self.assertEqual(work(self.db), (0, 1, 0))
        self.at("2026-11-05T13:00:00Z")
        self.assertEqual(work(self.db), (1, 0, 0))

    def test_import(self):
        self.subscribe("ann@example.org")
        (self.folder / "fair.csv").write_text("email,name\nann@example.org,Ann\nbo@example.org,Bo\n,Cy\n")
        self.assertEqual(lists.import_file(self.db, self.folder / "fair.csv"), (1, 2))
        self.assertEqual(lists.card(self.db, "bo@example.org"), "bo@example.org  active  since 2026-11-03  received 0")

    def test_month(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello")
        queue.newsletter(self.db, "Later", "Hello", "2026-12-05 12:00")
        work(self.db)
        self.assertEqual([line.split("  ")[2:] for line in lists.month(self.db, "2026-11")], [["News", "sent 1", "failed 0"]])
        self.assertEqual(lists.month(self.db, "2026-12"), ["2  2026-12-05 12:00  Later  sent 0  failed 0"])

    def test_blocked_after_three_bounces(self):
        self.subscribe("ann@example.org")
        for _ in range(3):
            readers.bounce(self.db, "ann@example.org")
        self.assertEqual(queue.newsletter(self.db, "News", "Hello"), (1, 0))
        self.subscribe("ann@example.org")
        self.assertEqual(queue.newsletter(self.db, "News", "Hello"), (2, 1))


if __name__ == "__main__":
    unittest.main()
