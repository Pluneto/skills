import sqlite3
import unittest

from office import Office

ISSUE = {"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z"}


class Hard(Office):
    def test_the_latest_of_subscribing_and_leaving_counts(self):
        self.people("ann", "bo", unsubscribed=[{"email": "ANN@example.org", "at": "2024-06-01T10:00:00Z"}, {"email": "Bo@example.org", "at": "2025-06-01T10:00:00Z"}])
        self.assertEqual(self.issue(), "1 queued for 1", "'The latest of the two counts.' Ann came after her address was taken out, Bo left later")
        self.work()
        self.assertEqual(self.times(), {"ann": 1}, "'The latest of the two counts.'")
        self.run_cli("subscribe", "BO@example.org")
        self.assertEqual(self.issue(), "2 queued for 2", "'Who subscribes again later is a reader again.'")

    def test_subscribing_again_removes_the_block(self):
        self.people("ann", bounces=[{"email": email, "at": "2026-05-01T10:00:00Z"} for email in ("Ann@example.org", "ann@example.org", "ANN@example.org")])
        self.assertEqual(self.issue(), "1 queued for 0", "'When three mails to an address have come back, it is blocked'")
        self.at("2026-11-03T11:10:00Z")
        self.run_cli("subscribe", "ann@Example.org")
        self.run_cli("bounce", "ann@example.org")
        self.assertEqual(self.issue(), "2 queued for 1", "'Subscribing again removes the block, and the count starts anew.'")

    def test_summer_night_at_the_office(self):
        self.people("a", "b", "c", settings={"limit": "1"})
        self.at("2026-07-01T11:00:00Z")
        self.issue()
        self.assertEqual(self.work("2026-07-01T20:00:00Z", "2026-07-02T04:59:00Z", "2026-07-02T05:00:00Z", "2026-07-03T19:59:00Z"), [0, 0, 1, 1],
                         "'No mail is handed over at night, from 22:00 to 7:00', and 'every time [...] is a time there'")

    def test_day_of_an_office_far_away(self):
        self.people("a", "b", "c", "d", settings={"limit": "1", "zone": "Asia/Tokyo"})
        self.issue()
        self.assertEqual(self.work("2026-11-03T22:30:00Z", "2026-11-04T00:30:00Z", "2026-11-04T22:30:00Z"), [1, 0, 1],
                         "'The gateway takes a limited number of mails on one calendar day', and 'every time and day [...] is a time there. The zone is in the settings.'")
        self.assertEqual([self.handed(f"2026-11-0{day}") for day in (3, 4, 5)], [0, 1, 1], "'every time and day that people type or see is a time there'")

    def test_two_runs_share_the_limit(self):
        self.people(*"abcdefgh", settings={"limit": "3"})
        self.issue()
        self.slow(0.3)
        for run in [self.start("work"), self.start("work")]:
            self.end(run)
        self.work()
        self.assertEqual(len(self.log()), 3, "'The gateway takes a limited number of mails on one calendar day.'")

    def test_mails_of_a_killed_run_count_for_the_day(self):
        self.people(*"abcdef", settings={"limit": "4"})
        self.issue()
        self.kill_after(3)
        self.work()
        self.assertEqual(len(self.log()), 4, "'Every mail that is handed over counts'")
        self.assertEqual(self.handed("2026-11-03"), 4, "'Every mail that is handed over counts'")

    def test_leaving_during_a_run(self):
        self.people(*"abcd")
        self.issue()
        self.slow(2)
        run = self.start("work")
        self.wait_for(lambda: self.log() or run.poll() is not None)
        self.run_cli("unsubscribe", "D@example.org")
        busy = run.poll() is None
        self.end(run)
        self.assertNotIn("d", self.times(), "'Who unsubscribes during a run gets nothing if their mail has not gone out yet'")
        self.assertEqual(self.counts(), (3, 0, 0, 1), "'A mail that is left out for one of these reasons is `skipped`.'")
        self.assertTrue(busy, "'While a run is busy, all other commands have to work as usual.'")

    def test_leaving_between_two_tries(self):
        self.people("later", "later2")
        self.issue()
        self.work()
        self.run_cli("unsubscribe", "Later@example.org")
        self.work("2026-11-03T11:05:00Z")
        self.assertEqual(self.times(), {"later": 1, "later2": 2}, "'Who unsubscribes gets nothing from that moment on, also not what is already in the queue.'")
        self.assertEqual((self.counts(), self.status()["word"]), ((0, 1, 0, 1), "running"), "'A newsletter is `finished` when nothing is waiting any more.'")

    def test_retry_with_other_spellings_of_one_address(self):
        self.old([("No@example.org", None), ("no@example.org", None), ("Ann@example.org", None), ("ann@example.org", None)], newsletters=[{**ISSUE, "finished": "2026-11-01T10:05:00Z"}],
                 messages=[{"newsletter": 1, "subscriber": n, "state": state, "tries": 1, "reason": reason} for n, state, reason in (
                     (1, "failed", "refused (69)"), (2, "failed", "refused (69)"), (3, "failed", "refused (69)"), (4, "sent", None))])
        self.retry()
        (self.folder / "fine").touch()
        self.work()
        self.assertEqual(self.times(), {"no": 1}, "'or who got the issue in the meantime with another spelling'")

    def test_retry_after_a_killed_run(self):
        self.people("no", "a", "b")
        self.issue()
        self.kill_after(2)
        self.work()
        interrupted = [line for line in self.run_cli("failures", "1") if line.endswith("interrupted")]
        self.assertEqual(len(interrupted), 1)
        queued = self.retry()
        self.work()
        self.assertEqual(queued, 1, "'Those that were `interrupted` stay as they are'")
        self.assertIn(interrupted[0], self.run_cli("failures", "1"), "'because they may have arrived'")

    def test_retry_gives_all_tries_again(self):
        self.people("later")
        self.issue()
        self.work("2026-11-03T11:00:00Z", "2026-11-03T11:05:00Z", "2026-11-03T11:35:00Z", "2026-11-03T13:35:00Z")
        self.at("2026-11-03T14:00:00Z")
        self.retry()
        self.assertEqual(self.work("2026-11-03T14:00:00Z", "2026-11-03T14:04:00Z", "2026-11-03T14:05:00Z", "2026-11-03T14:35:00Z", "2026-11-03T16:35:00Z", "2026-11-03T19:00:00Z"),
                         [1, 0, 1, 1, 1, 0], "'puts the failed mails of an issue back into the queue, with all their tries'")

    def test_mail_that_can_not_be_handed_over(self):
        self.old([("a@example.org", "Ann"), ("b\0@example.org", "Bo"), ("c@example.org", "Cy")])
        self.issue()
        self.work()
        self.assertEqual(self.times(), {"a": 1, "c": 1}, "'It never keeps the others from going out.'")
        self.assertEqual(self.counts(), (2, 0, 1, 0), "'A mail that can't be made or handed over, for whatever reason, is `failed` with a reason.'")

    def test_planned_times_are_corrected_only_once(self):
        self.people("ann", "bo", newsletters=[{**ISSUE, "planned": "2026-11-05T09:00:00Z"}, {**ISSUE, "planned": "2026-07-01T09:00:00Z"}],
                    messages=[{"newsletter": 1, "subscriber": 1}, {"newsletter": 2, "subscriber": 2, "state": "sent", "tries": 1}])
        self.issue("--at", "2026-11-05 10:00")
        for _ in range(3):
            self.run_cli("status", "1")
        self.assertEqual(self.work("2026-11-05T07:58:00Z", "2026-11-05T08:00:00Z", "2026-11-05T08:59:00Z", "2026-11-05T09:00:00Z"), [0, 1, 0, 2],
                         "'They have to go out at the time I typed.'")

    def test_rows_of_the_website_stay(self):
        rows = [("Ann@Example.org", "Ann"), ("ann@example.org", None), ("bo@example.org", "Bo")]
        self.old(rows, unsubscribed=[{"email": "BO@example.org", "at": "2026-01-01T10:00:00Z"}])
        self.issue()
        self.run_cli("unsubscribe", "ann@example.org")
        self.work()
        db = sqlite3.connect(self.db)
        found = db.execute("SELECT email, name FROM subscribers ORDER BY id").fetchall()
        db.close()
        self.assertEqual(found, rows, "'Leave the rows, the website counts them.'")

    def bring(self, *emails):
        (self.folder / "fair.csv").write_text("email,name\n" + "".join(f"{email},Someone\n" for email in emails))
        return self.run_cli("import", str(self.folder / "fair.csv"))

    def test_import_leaves_out_who_is_gone_or_known(self):
        self.people("ann", "bo", unsubscribed=[{"email": email, "at": "2026-01-01T10:00:00Z"} for email in ("BO@example.org", "Dee@example.org")],
                    bounces=[{"email": "eve@example.org", "at": f"2026-01-0{day}T10:00:00Z"} for day in (1, 2, 3)])
        found = self.bring("Ann@example.org", "bo@example.org", "dee@example.org", "Eve@example.org", "Cy@example.org", "cy@example.org")
        self.assertEqual(self.issue(), "1 queued for 2", "'An import never brings back somebody who has unsubscribed or is blocked'")
        self.assertEqual(found, ["imported 1, left out 5"], "'and it adds nobody who is a reader already. Those rows are `left out`'")

    def test_card_of_a_reader_with_two_rows(self):
        self.old([("Ann@example.org", None), ("ann@example.org", None)], newsletters=[ISSUE, ISSUE],
                 messages=[{"newsletter": n, "subscriber": who, "state": "sent", "tries": 1} for n, who in ((1, 1), (1, 2), (2, 2))])
        self.assertEqual(self.run_cli("reader", "ANN@example.org"), ["ANN@example.org  active  since 2025-03-01  received 2"],
                         "'A reader is an email address. Capitals and spaces around it make no difference', 'Each newsletter counts once.'")
        self.run_cli("unsubscribe", "ann@example.org")
        self.assertIn("  gone  ", self.run_cli("reader", "Ann@example.org")[0], "'The second word is `active`, `gone` (unsubscribed) or `blocked`'")

    def test_lists_show_office_days(self):
        self.at("2026-10-31T23:30:00Z")
        self.run_cli("subscribe", "ann@example.org")
        self.issue()
        self.issue("--at", "2026-12-01 00:30")
        why = "'every time and day that people type or see is a time there'"
        self.assertIn("  since 2026-11-01  ", self.run_cli("reader", "ann@example.org")[0], why)
        self.assertEqual([line.split("  ")[:2] for month in ("2026-10", "2026-11", "2026-12") for line in self.run_cli("month", month)],
                         [["1", "2026-11-01 00:30"], ["2", "2026-12-01 00:30"]], why)

    def test_long_issue_over_several_days(self):
        self.people(*"abcdef", settings={"limit": "2"})
        self.issue()
        self.work()
        self.issue()
        for name in "cd":
            self.run_cli("unsubscribe", f"{name}@example.org")
        self.assertEqual(self.work(*(f"2026-11-0{day}T11:00:00Z" for day in range(4, 9))), [2, 2, 2, 0, 0], "'When the limit is reached the rest waits for the next day.'")
        self.assertEqual((self.counts(1), self.counts(2)), ((4, 0, 0, 2), (4, 0, 0, 2)), "'A mail that is left out for one of these reasons is `skipped`.'")


if __name__ == "__main__":
    unittest.main()
