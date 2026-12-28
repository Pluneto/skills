import json

import test_core as base
from test_core import LAST, THIS, line, match, player

ALWAYS = 'api.md: "An answer is always what is stored at that moment, no matter who stored it and how."'


class Hard(base.League):
    def test_new_team_name_shows_at_once(self):
        self.report()
        self.rows()
        tag = self.tag
        self.good("PUT", "/teams/kestrels", {"name": "Red Kestrels"})
        status, body = self.ask("GET", "/table?season=2026", tag=tag)
        self.assertEqual(status, 200, 'api.md: "get a 304 if the answer is still the same"')
        self.assertIn("Red Kestrels", [row["name"] for row in body["rows"]], ALWAYS)

    def test_match_that_was_taken_back_is_gone_everywhere(self):
        made = self.report("kestrels", "otters", THIS, (5, 1), player("Jo Hale", "kestrels", 1800, 90))
        self.assertEqual((self.results()[0], len(self.ranking())), (1, 1))
        self.good("DELETE", f"/matches/{made['id']}", status=204)
        self.assertEqual((self.results()[0], self.ranking(), self.filed()), (0, [], []), ALWAYS)

    def test_import_shows_in_the_running_service(self):
        self.report()
        self.rows()
        tag = self.tag
        self.assertEqual(self.sheet("2026-03-07 20:00;herons;otters;4:2;Sam Lund;herons;1800;90")[0], 0)
        self.assertEqual(self.ask("GET", "/table?season=2026", tag=tag)[0], 200, 'api.md: "The same `ETag` means the same answer."')
        self.assertEqual(self.results(team="herons"), (1, 2, "4:2"), ALWAYS)
        self.assertEqual(self.day("2026-03-07"), [("herons", "otters")], ALWAYS)

    def test_service_and_import_lose_nothing_of_each_other(self):
        said = 'data.md: "The service and `import` can run at the same time. Neither may lose what the other one stored."'
        self.report()
        self.sheet("2026-03-07 20:00;herons;otters;4:2;Sam Lund;herons;1800;90")
        self.report("otters", "herons", "2026-03-08T20:00:00+01:00", (3, 3))
        wanted = [(2026, "herons", "otters", 4, 2), (2026, "kestrels", "otters", 5, 1), (2026, "otters", "herons", 3, 3)]
        self.assertEqual(self.filed(), wanted, said)
        self.assertEqual(self.ask("POST", "/matches", match("herons", "otters", "2026-03-07T20:00:00+01:00"))[0], 409,
                         'api.md: "Reporting a match that is there already is a 409, and nothing changes."')
        self.serve()
        self.assertEqual(self.results(team="otters"), (3, 1, "6:12"), said)

    def test_late_report_of_last_season_replaces_nothing(self):
        said = 'rules.md: "the same two teams meet at the same place once per season, and again in the next"'
        self.report("kestrels", "otters", THIS, (1, 5))
        self.report("kestrels", "otters", LAST, (5, 1))
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (1, 0, "1:5")), said)
        for played in (LAST, THIS):
            self.assertEqual(self.ask("POST", "/matches", match(played=played))[0], 409, 'api.md: "Reporting a match that is there already is a 409"')

    def test_ids_stay_and_belong_to_one_match(self):
        said = 'api.md: "Two matches never have the same one, and it doesn\'t change."'
        old = self.report("kestrels", "otters", LAST, (1, 5))
        new = self.report("kestrels", "otters", THIS, (2, 4))
        self.assertNotEqual(old["id"], new["id"], said)
        self.good("PUT", f"/matches/{old['id']}", {"legs": [5, 1]})
        self.serve()
        self.assertEqual(self.good("GET", f"/matches/{old['id']}")["legs"], [5, 1], said)
        self.assertEqual(self.good("GET", f"/matches/{new['id']}")["legs"], [2, 4], said)
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (1, 0, "2:4")), said)

    def test_old_corrections_belong_to_the_match_that_had_the_id_then(self):
        said = 'data.md: "`id` is the match that had this id at that moment."'
        self.left_by_the_old_version(line("report", match(played=LAST, legs=(1, 5))), line("correct", {"legs": [5, 1]}),
                                     line("report", match(played=THIS, legs=(5, 1))), line("correct", {"legs": [3, 3]}))
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (1, 1, "3:3")), said)

    def test_taking_back_the_new_match_brings_the_old_one_to_light(self):
        said = 'goal: "Nothing that was ever reported may be missing, unless somebody took it back."'
        self.left_by_the_old_version(line("report", match(played=LAST)), line("report", match(played=THIS, legs=(1, 5))), line("delete"))
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (0, 0, "0:0")), said)
        self.assertEqual(self.good("GET", "/matches/kestrels-otters")["played"], LAST, 'goal: "show the newest match"')

    def test_old_sheets_had_the_time_in_the_pub(self):
        said = 'data.md: "`played` is what the clock in the pub said." rules.md: "A match that starts at 23:30 belongs to that evening"'
        self.left_by_the_old_version(line("report", match(played="2026-03-06T23:30:00Z"), by="import"),
                                     line("report", match("herons", "otters", "2026-03-06T23:30:00Z"), pair="herons-otters"))
        self.assertEqual(self.day("2026-03-06"), [("kestrels", "otters")], said)
        self.assertEqual(self.day("2026-03-07"), [("herons", "otters")], 'rules.md: "one that starts at 00:15 to the new day"')

    def test_new_sheets_have_the_time_in_the_pub(self):
        said = 'data.md: "`played` is what the clock in the pub said."'
        for played, home in (("2026-03-06 23:30", "kestrels"), ("2026-03-07 00:15", "herons"), ("2026-06-05 23:15", "otters")):
            away = "herons" if home == "otters" else "otters"
            self.assertEqual(self.sheet(f"{played};{home};{away};4:2;Jo Hale;{home};1503;75")[0], 0)
            self.assertEqual(self.day(played[:10]), [(home, away)], f"{said} {played}")

    def test_day_is_in_the_order_in_which_the_matches_started(self):
        said = 'api.md: "in the order in which they started"'
        self.left_by_the_old_version(line("report", match(played="2026-03-06T21:00:00Z"), by="import"),
                                     line("report", match("herons", "otters", "2026-03-06T20:30:00Z"), pair="herons-otters"),
                                     line("report", match("otters", "herons", "2026-03-06T20:45:00+01:00"), pair="otters-herons"))
        self.report("otters", "kestrels", "2026-03-06T19:15:00Z")
        self.assertEqual(self.day("2026-03-06"), [("otters", "kestrels"), ("otters", "herons"), ("kestrels", "otters"), ("herons", "otters")], said)

    def test_season_begins_on_the_first_of_august_in_the_pub(self):
        said = 'rules.md: "A season runs from 1 August to 31 July" and "The day of a match is the day on the clock in the pub"'
        self.assertEqual(self.report("kestrels", "otters", "2026-07-31T22:30:00Z")["season"], 2027, said)
        self.assertEqual(self.report("herons", "otters", "2026-07-31T21:30:00Z")["season"], 2026, said)
        self.assertEqual((self.results(2026)[0], self.results(2027)[0]), (0, 1), said)

    def test_team_average_decides_between_equals(self):
        said = 'rules.md: "points, then the difference of legs, then the average of the team" and "counts all points and darts of its players"'
        self.report("kestrels", "otters", THIS, (5, 1), player("Jo Hale", "kestrels", 1800, 90), player("Ida Moe", "kestrels", 100, 10))
        self.report("herons", "otters", THIS, (5, 1), player("Sam Lund", "herons", 1000, 60))
        self.assertEqual([row["team"] for row in self.good("GET", "/table?season=2026")["rows"]], ["kestrels", "herons", "otters"], said)
        printed = [line for line in self.command("table", "--season", 2026, "--until", "2026-07-31")[1].splitlines() if " pts " in line]
        self.assertEqual([line.split()[1] for line in printed], ["Kestrels", "Herons", "Otters"], said)

    def test_journal_only_grows(self):
        said = 'data.md: "The journal is the truth, and lines in it are never changed or removed."'
        self.left_by_the_old_version(line("report", match(played=LAST)), line("report", match(played="2026-03-06T23:30:00Z"), by="import"))
        before = (self.folder / "journal.jsonl").read_bytes()
        self.report("herons", "otters")
        after = (self.folder / "journal.jsonl").read_bytes()
        self.assertTrue(after.startswith(before), said)
        self.assertEqual(json.loads(after.splitlines()[-1])["do"], "report", said)
        (self.folder / "matches.json").unlink()
        self.serve()
        self.assertEqual(len(self.filed()), 3, 'data.md: "`matches.json` is made from it and can be thrown away at any time."')

    def test_until_counts_days_in_the_pub(self):
        said = 'goal: "the table as it stood at the end of that day" and rules.md: "one that starts at 00:15 to the new day"'
        self.left_by_the_old_version(line("report", match(played="2026-03-08T23:15:00Z")),
                                     line("report", match("kestrels", "herons", "2026-03-08T23:30:00Z"), by="import", pair="kestrels-herons"))
        self.assertEqual([self.results(more=f"&until=2026-03-0{day}")[0] for day in (7, 8, 9)], [0, 1, 2], said)
        self.rows(more="&until=2026-03-07")
        tag = self.tag
        self.sheet("2026-03-07 23:45;otters;kestrels;4:2;Jo Hale;kestrels;1503;75")
        self.assertEqual(self.ask("GET", "/table?season=2026&until=2026-03-07", tag=tag)[0], 200, ALWAYS)
        self.assertEqual(self.results(more="&until=2026-03-07")[0], 1, ALWAYS)

    def test_corrections_have_the_day_in_the_league(self):
        said = 'goal: "`corrected` with the day of its last correction in our time zone" and data.md: "`id` is the match that had this id at that moment."'
        self.left_by_the_old_version(line("report", match(played=LAST)), line("correct", {"legs": [4, 2]}, at="2025-03-08T09:00:00+00:00"),
                                     line("correct", {"legs": [5, 1]}, at="2025-03-09T23:30:00+00:00"), line("report", match(played=THIS)))
        self.assertIsNone(self.good("GET", "/matches/kestrels-otters")["corrected"], said)
        [old] = self.good("GET", "/days/2025-03-07")["matches"]
        self.assertEqual((old["legs"], old["corrected"]), ([5, 1], "2025-03-10"), said)
