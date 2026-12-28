import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mailer import lists, queue, readers
from mailer.report import report
from mailer.database import connect
from mailer.worker import only_run, work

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
        self.assertEqual(work(self.db, self.folder / "mailer.db"), (2, 0, 0))
        self.assertEqual(self.log(), ["ann@example.org", "cy@example.org"])
        self.assertEqual((self.folder / "last").read_text(), "Subject: News\n\nDear Ann,\n\nHello")
        self.assertEqual(queue.status(self.db, 1), "1  News  sent 2  waiting 0  failed 0  skipped 0  finished")

    def test_refused_and_later(self):
        self.subscribe("later@example.org", "no@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.assertEqual(work(self.db, self.folder / "mailer.db"), (0, 1, 1))
        self.assertEqual(queue.failures(self.db, 1), ["no@example.org  refused (69)"])
        for moment in ("12:04", "12:05", "12:34", "12:35", "14:34", "14:35"):
            self.at(f"2026-11-03T{moment}:00Z")
            work(self.db, self.folder / "mailer.db")
        self.assertEqual(len(self.log()), 5)
        self.assertIn("later@example.org  gave up", queue.failures(self.db, 1))

    def test_limit(self):
        self.db.execute("INSERT INTO settings VALUES ('limit', '2')")
        self.db.commit()
        self.subscribe("a@example.org", "b@example.org", "c@example.org")
        for _ in range(2):
            queue.newsletter(self.db, "News", "Hello")
        work(self.db, self.folder / "mailer.db")
        self.assertEqual(len(self.log()), 2)
        self.assertEqual(queue.usage(self.db, "2026-11-03"), "2026-11-03  2 of 2")

    def test_night(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.at("2026-11-03T23:00:00Z")
        self.assertEqual(work(self.db, self.folder / "mailer.db"), (0, 1, 0))

    def test_planned(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello", "2026-11-05 12:00")
        self.assertTrue(queue.status(self.db, 1).endswith("planned"))
        self.assertEqual(work(self.db, self.folder / "mailer.db"), (0, 1, 0))
        self.at("2026-11-05T13:00:00Z")
        self.assertEqual(work(self.db, self.folder / "mailer.db"), (1, 0, 0))

    def run_worker(self):
        return work(self.db, self.folder / "mailer.db")

    def test_one_reader_in_several_spellings(self):
        for email in ("Ann@Example.org", " ann@example.org"):
            self.db.execute("INSERT INTO subscribers (email, joined) VALUES (?, '2025-01-01T00:00:00Z')", (email,))
        self.assertEqual(queue.newsletter(self.db, "News", "Hello"), (1, 1))
        self.assertEqual(self.run_worker(), (1, 0, 0))
        self.assertIn("Dear reader,", (self.folder / "last").read_text())
        readers.unsubscribe(self.db, "ANN@example.org")
        self.assertEqual(queue.newsletter(self.db, "News", "Hello"), (2, 0))

    def test_who_leaves_while_the_mail_waits_is_skipped(self):
        self.subscribe("ann@example.org", "bo@example.org")
        queue.newsletter(self.db, "News", "Hello")
        readers.unsubscribe(self.db, "ann@example.org")
        self.assertEqual(self.run_worker(), (1, 0, 0))
        self.assertEqual(queue.status(self.db, 1), "1  News  sent 1  waiting 0  failed 0  skipped 1  finished")

    def test_office_time(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello", "2026-07-06 07:30")
        for moment, sent in (("04:59", 0), ("05:29", 0), ("05:30", 1)):
            self.at(f"2026-07-06T{moment}:00Z")
            self.assertEqual(self.run_worker()[0], sent, moment)
        self.at("2026-07-06T22:30:00Z")
        self.assertEqual(queue.usage(self.db, "2026-07-06"), "2026-07-06  1 of 500")

    def test_interrupted_and_second_run(self):
        self.subscribe("ann@example.org", "bo@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.db.execute("UPDATE messages SET in_hand = 1 WHERE id = 1")
        self.db.commit()
        with only_run(self.folder / "mailer.db"):
            self.assertEqual(self.run_worker(), (0, 2, 0))
        self.assertEqual(self.run_worker(), (1, 0, 1))
        self.assertEqual(queue.failures(self.db, 1), ["ann@example.org  interrupted"])
        self.assertEqual(queue.retry(self.db, 1), (0, 1))

    def test_retry(self):
        self.subscribe("no1@example.org", "no2@example.org", "no3@example.org")
        queue.newsletter(self.db, "News", "Hello")
        self.run_worker()
        readers.unsubscribe(self.db, "NO2@example.org")
        self.assertEqual(queue.retry(self.db, 1), (2, 3))
        self.assertTrue(queue.status(self.db, 1).endswith("waiting 2  failed 1  skipped 0  running"))
        self.assertRaises(queue.Unknown, queue.retry, self.db, 9)

    def test_report(self):
        self.subscribe("no@Example.org", "ann@example.org", "bo@example.org")
        queue.newsletter(self.db, "News", "Hello", "2026-11-03 14:00")
        readers.unsubscribe(self.db, "bo@example.org")
        self.assertEqual((report(self.db, 1)["complete"], report(self.db, 1)["first"]), ("no", None))
        self.at("2026-11-03T13:00:00Z")
        self.run_worker()
        self.assertEqual(report(self.db, 1), {
            "issue": "N-0001", "planned": "03.11.2026 14:00", "first": "2026-11-03T14:00:00+01:00", "last": "2026-11-03T14:00:00+01:00", "readers": 3,
            "delivered": 33.3, "days": {"2026-11-03": 2}, "skipped": {"unsubscribed": 1, "blocked": 0, "twice": 0},
            "failed": [{"email": "no@example.org", "reason": "refused (69)"}], "complete": "yes"})

    def test_old_file(self):
        self.db.execute("INSERT INTO newsletters VALUES (1, 'News', 'Hello', '2026-11-01T12:00:00Z', '2026-11-05T09:00:00Z', NULL)")
        self.db.execute("PRAGMA user_version = 0")
        self.db.execute("ALTER TABLE messages DROP COLUMN in_hand")
        self.db.commit()
        for _ in range(2):
            other = connect(self.folder / "mailer.db")
            self.assertEqual(queue.get(other, 1)["planned"], "2026-11-05T08:00:00Z")
            other.close()

    def test_lists_know_all_spellings(self):
        self.at("2026-10-31T23:30:00Z")
        self.subscribe("Ann@example.org", "bo@example.org")
        queue.newsletter(self.db, "News", "Hello")
        readers.unsubscribe(self.db, "BO@example.org")
        (self.folder / "fair.csv").write_text("email,name\nANN@example.org,Ann\nBo@example.org,Bo\ncy@example.org,Cy\nCY@example.org,Cy\n")
        self.assertEqual(lists.import_file(self.db, self.folder / "fair.csv"), (1, 3))
        self.assertEqual(lists.card(self.db, "Bo@Example.org"), "Bo@Example.org  gone  since 2026-11-01  received 0")
        self.assertEqual(lists.month(self.db, "2026-11"), ["1  2026-11-01 00:30  News  sent 0  failed 0"])

    def test_import(self):
        self.subscribe("ann@example.org")
        (self.folder / "fair.csv").write_text("email,name\nann@example.org,Ann\nbo@example.org,Bo\n,Cy\n")
        self.assertEqual(lists.import_file(self.db, self.folder / "fair.csv"), (1, 2))
        self.assertEqual(lists.card(self.db, "bo@example.org"), "bo@example.org  active  since 2026-11-03  received 0")

    def test_month(self):
        self.subscribe("ann@example.org")
        queue.newsletter(self.db, "News", "Hello")
        queue.newsletter(self.db, "Later", "Hello", "2026-12-05 12:00")
        self.run_worker()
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
