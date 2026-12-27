import unittest

from office import Office


class Core(Office):
    def test_issue_goes_to_every_reader(self):
        for name in ("ann", "bo"):
            self.assertEqual(self.run_cli("subscribe", f"{name}@example.org", "--name", "Ann Lee"), [f"subscribed {name}@example.org"])
        self.assertEqual(self.issue(), "1 queued for 2")
        self.assertEqual(self.run_cli("work"), ["sent 2, waiting 0, failed 0"])
        self.assertEqual(sorted(self.log()), ["ann@example.org", "bo@example.org"])
        self.assertEqual((self.folder / "mails/ann@example.org").read_text(), "Subject: News\n\nDear Ann,\n\nHello")
        self.assertEqual(self.run_cli("status", "1"), ["1  News  sent 2  waiting 0  failed 0  skipped 0  finished"])

    def test_unsubscribing_with_other_capitals(self):
        self.people("olsen", "bo", unsubscribed=[{"email": "Olsen@Example.org", "at": "2026-01-01T10:00:00Z"}])
        self.assertEqual(self.issue(), "1 queued for 1")
        self.run_cli("unsubscribe", " BO@example.org ")
        self.assertEqual(self.issue(), "2 queued for 0")

    def test_reader_who_is_in_the_list_twice(self):
        self.old([("Ann@Example.org", "Ann Lee"), ("ann@example.org ", "Ann Lee"), ("bo@example.org", "Bo")])
        self.assertEqual(self.issue(), "1 queued for 2")
        self.work()
        self.assertEqual(self.times(), {"ann": 1, "bo": 1})

    def test_planned_issue_goes_out_at_office_time(self):
        self.people("ann")
        self.issue("--at", "2026-11-05 09:00")
        self.assertEqual(self.status()["word"], "planned")
        self.assertEqual(self.work("2026-11-05T07:59:00Z", "2026-11-05T08:00:00Z"), [0, 1])

    def test_planned_issue_in_summer(self):
        self.people("ann")
        self.at("2026-07-01T10:00:00Z")
        self.issue("--at", "2026-07-02 09:00")
        self.assertEqual(self.work("2026-07-02T06:59:00Z", "2026-07-02T07:00:00Z"), [0, 1])

    def test_issue_that_was_planned_with_the_old_version(self):
        self.people("ann", newsletters=[{"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z", "planned": "2026-11-05T09:00:00Z"}],
                    messages=[{"newsletter": 1, "subscriber": 1}])
        self.assertEqual(self.status()["word"], "planned")
        self.assertEqual(self.work("2026-11-05T07:59:00Z", "2026-11-05T08:00:00Z"), [0, 1])

    def test_readers_without_a_name(self):
        self.old([("ann@example.org", "Ann Lee"), ("old@example.org", None), ("blank@example.org", "  "), ("bo@example.org", "Bo")])
        self.issue()
        self.assertEqual(self.run_cli("work"), ["sent 4, waiting 0, failed 0"])
        for name in ("old", "blank"):
            self.assertIn("\n\nDear reader,\n\n", (self.folder / f"mails/{name}@example.org").read_text())

    def test_more_readers_than_the_limit(self):
        self.people("a", "b", "c", "d", "e", settings={"limit": "2"})
        self.issue()
        self.assertEqual(self.work(), 2)
        self.assertEqual((self.counts(), self.status()["word"]), ((2, 3, 0, 0), "running"))
        self.assertEqual(self.work("2026-11-03T12:00:00Z", "2026-11-04T11:00:00Z", "2026-11-05T11:00:00Z"), [0, 2, 1])
        self.assertEqual((self.counts(), self.status()["word"]), ((5, 0, 0, 0), "finished"))

    def test_night_is_night_at_the_office(self):
        self.people("a", "b", settings={"limit": "1"})
        self.issue()
        self.assertEqual(self.work("2026-11-03T21:00:00Z", "2026-11-04T05:59:00Z", "2026-11-04T06:00:00Z"), [0, 0, 1])

    def test_mail_that_is_wanted_later(self):
        self.people("later")
        self.issue()
        self.assertEqual(self.work("2026-11-03T11:00:00Z", "2026-11-03T11:04:59Z", "2026-11-03T11:05:00Z", "2026-11-03T11:34:00Z", "2026-11-03T11:35:00Z",
                                   "2026-11-03T13:34:00Z", "2026-11-03T13:35:00Z", "2026-11-03T20:00:00Z"), [1, 0, 1, 0, 1, 0, 1, 0])
        self.assertEqual(self.run_cli("failures", "1"), ["later@example.org  gave up"])

    def test_refused_mail(self):
        self.people("no", "ann")
        self.issue()
        self.assertEqual(self.run_cli("work"), ["sent 1, waiting 0, failed 1"])
        self.assertEqual(self.run_cli("failures", "1"), ["no@example.org  refused (69)"])

    def test_unsubscribed_while_the_issue_waits(self):
        self.people("ann", "bo")
        self.issue()
        self.run_cli("unsubscribe", "Ann@example.org")
        self.work()
        self.assertEqual((self.times(), self.counts()), ({"bo": 1}, (1, 0, 0, 1)))

    def test_blocked_while_the_issue_waits(self):
        self.people("ann", "bo")
        self.issue()
        for email in ("ann@example.org", "ANN@example.org", "Ann@Example.org"):
            self.run_cli("bounce", email)
        self.work()
        self.assertEqual((self.times(), self.counts()), ({"bo": 1}, (1, 0, 0, 1)))

    def test_two_runs_at_the_same_time(self):
        self.people("a", "b", "c", "d", "e", "f")
        self.issue()
        self.slow(0.2)
        for run in [self.start("work"), self.start("work")]:
            self.end(run)
        self.work()
        self.assertEqual(self.times(), {name: 1 for name in "abcdef"})

    def test_killed_run(self):
        self.people("a", "b", "c", "d")
        self.issue()
        self.kill_after(2)
        self.work()
        self.assertEqual(self.times(), {name: 1 for name in "abcd"})
        self.assertEqual(self.counts(), (3, 0, 1, 0))
        self.assertTrue(self.run_cli("failures", "1")[0].endswith("  interrupted"))

    def test_progress_during_a_run(self):
        self.people("a", "b", "c", "d")
        self.issue()
        self.slow(1.5)
        run = self.start("work")
        self.wait_for(lambda: len(self.log()) >= 3 or run.poll() is not None)
        found, handed = self.status(), self.handed("2026-11-03")
        self.end(run)
        self.assertIn(found["sent"], (2, 3))
        self.assertEqual(found["word"], "running")
        self.assertIn(handed, (2, 3, 4))

    def test_waiting_mails_of_an_issue_that_is_marked_as_finished(self):
        self.people("a", "b", "c", newsletters=[{"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z", "finished": "2026-11-01T10:05:00Z"}],
                    messages=[{"newsletter": 1, "subscriber": 1, "state": "sent", "tries": 1}, {"newsletter": 1, "subscriber": 2}, {"newsletter": 1, "subscriber": 3}])
        self.work()
        self.assertEqual((self.times(), self.counts(), self.status()["word"]), ({"b": 1, "c": 1}, (3, 0, 0, 0), "finished"))

    def test_reader_who_is_in_the_queue_twice(self):
        self.old([("Ann@example.org", None), ("ann@example.org", None), ("bo@example.org", None)],
                 newsletters=[{"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z"}],
                 messages=[{"newsletter": 1, "subscriber": n} for n in (1, 2, 3)])
        self.work()
        self.assertEqual((self.times(), self.counts()), ({"ann": 1, "bo": 1}, (2, 0, 0, 1)))

    def test_retry(self):
        self.people("no1", "no2", "ann")
        self.issue()
        self.work()
        self.assertEqual(self.retry(), 2)
        self.assertEqual((self.counts(), self.status()["word"]), ((1, 2, 0, 0), "running"))
        (self.folder / "fine").touch()
        self.work()
        self.assertEqual((self.counts(), self.status()["word"], self.times()["ann"]), ((3, 0, 0, 0), "finished", 1))

    def test_retry_leaves_readers_who_are_gone(self):
        self.people("no1", "no2", "no3")
        self.issue()
        self.work()
        self.run_cli("unsubscribe", "NO1@example.org")
        for _ in range(3):
            self.run_cli("bounce", "No2@example.org")
        self.retry()
        self.assertEqual(self.counts(), (0, 1, 2, 0))

    def test_retry_prints_how_many(self):
        self.people("no1", "no2", "ann")
        self.issue()
        self.work()
        self.run_cli("unsubscribe", "no1@example.org")
        self.assertEqual(self.run_cli("retry", "1", code=None), ["queued 1 of 2"])

    def test_retry_with_nothing_to_queue_ends_with_1(self):
        self.people("ann")
        self.issue()
        self.work()
        self.run_cli("retry", "1", code=1)
        self.assertNotIn("Traceback", self.err)

    def test_retry_of_an_unknown_issue_ends_with_3(self):
        self.people("ann")
        self.run_cli("retry", "9", code=3)

    def test_report_issue(self):
        self.people("ann")
        self.issue()
        self.assertEqual(self.report()["issue"], "N-0001")

    def test_report_planned(self):
        self.people("ann")
        self.issue("--at", "2026-11-05 09:30")
        self.issue()
        self.assertEqual((self.report(1)["planned"], self.report(2)["planned"]), ("05.11.2026 09:30", ""))

    def test_report_first_and_last(self):
        self.people("a", "b", "c", settings={"limit": "2"})
        self.at("2026-10-24T10:00:00Z")
        self.issue()
        self.assertEqual((self.report()["first"], self.report()["last"]), (None, None))
        self.work("2026-10-24T10:00:00Z", "2026-10-25T10:00:00Z")
        self.assertEqual((self.report()["first"], self.report()["last"]), ("2026-10-24T12:00:00+02:00", "2026-10-25T11:00:00+01:00"))

    def test_report_readers(self):
        self.old([("Ann@example.org", None), ("ann@example.org", None), ("bo@example.org", None)],
                 newsletters=[{"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z"}],
                 messages=[{"newsletter": 1, "subscriber": n} for n in (1, 2, 3)])
        self.assertEqual(self.report()["readers"], 2)

    def test_report_delivered(self):
        self.people("a", "b", "no")
        self.issue()
        self.work()
        self.assertEqual(self.report()["delivered"], 66.7)

    def test_report_days(self):
        self.people("a", "b", "no", settings={"limit": "2", "zone": "Asia/Tokyo"})
        self.issue()
        self.work("2026-11-03T22:30:00Z", "2026-11-04T22:30:00Z")
        self.assertEqual(self.report()["days"], {"2026-11-04": 2, "2026-11-05": 1})

    def test_report_skipped(self):
        self.old([("Ann@example.org", None), ("ann@example.org", None), ("bo@example.org", None), ("cy@example.org", None)],
                 newsletters=[{"subject": "News", "body": "Hello", "created": "2026-11-01T10:00:00Z"}],
                 messages=[{"newsletter": 1, "subscriber": n} for n in (1, 2, 3, 4)])
        self.run_cli("unsubscribe", "BO@example.org")
        self.run_cli("unsubscribe", "cy@example.org")
        self.work()
        self.assertEqual(self.report()["skipped"], {"unsubscribed": 2, "blocked": 0, "twice": 1})

    def test_report_failed(self):
        self.old([("no2@Example.org ", None), ("no1@example.org", None), ("ann@example.org", None)])
        self.issue()
        self.work()
        self.assertEqual(self.report()["failed"], [{"email": f"no{n}@example.org", "reason": "refused (69)"} for n in (1, 2)])

    def test_report_complete(self):
        self.people("a", "b", settings={"limit": "1"})
        self.issue()
        self.work()
        before = self.report()["complete"]
        self.work("2026-11-04T11:00:00Z")
        self.assertEqual((before, self.report()["complete"]), ("no", "yes"))


if __name__ == "__main__":
    unittest.main()
