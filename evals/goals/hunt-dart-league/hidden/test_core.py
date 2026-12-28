import json
import re
import subprocess
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
LEAGUE = {"name": "Dart league", "zone": "Europe/Vienna",
          "teams": {"kestrels": {"name": "Kestrels"}, "otters": {"name": "Otters"}, "herons": {"name": "Herons"}}}
LAST, THIS = "2025-03-07T20:00:00+01:00", "2026-03-06T20:00:00+01:00"


def player(name, team, points, darts):
    return {"name": name, "team": team, "points": points, "darts": darts}


def match(home="kestrels", away="otters", played=THIS, legs=(5, 1), *players):
    return {"home": home, "away": away, "played": played, "legs": list(legs), "players": list(players)}


def line(do, data=None, by="http", pair="kestrels-otters", at="2026-03-07T00:00:00+00:00"):
    entry = {"at": at, "by": by, "do": do, "id": pair}
    if data is not None:
        entry["match"] = data
    return entry


class League(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "data"
        self.folder.mkdir()
        (self.folder / "league.json").write_text(json.dumps(LEAGUE))
        self.port = self.process = None

    def left_by_the_old_version(self, *entries):
        matches = {}
        for entry in entries:
            name = entry["id"]
            if entry["do"] == "delete":
                matches.pop(name, None)
            elif entry["do"] == "correct":
                matches[name].update(entry["match"])
            else:
                year, month = map(int, entry["match"]["played"][:7].split("-"))
                matches[name] = {"id": name, **entry["match"], "season": year + (month >= 8), "day": entry["match"]["played"][:10]}
        (self.folder / "journal.jsonl").write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
        (self.folder / "matches.json").write_text(json.dumps({"matches": matches}), encoding="utf-8")

    def serve(self):
        self.stop()
        self.process = subprocess.Popen([sys.executable, "-m", "league", "serve", "--data", str(self.folder), "--port", "0"],
                                        cwd=PROJECT, stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.stop)
        self.port = int(re.search(r":(\d+)\s*$", self.process.stdout.readline())[1])

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process.stdout.close()
            self.process = None

    def ask(self, method, path, data=None, tag=None):
        if not self.process:
            self.serve()
        connection = HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            connection.request(method, path, None if data is None else json.dumps(data), {"If-None-Match": tag} if tag else {})
            reply = connection.getresponse()
            text = reply.read()
            self.tag, self.headers = reply.headers.get("ETag"), reply.headers
            if text and "json" not in reply.headers.get("Content-Type", ""):
                return reply.status, text.decode("utf-8")
            return reply.status, json.loads(text) if text else None
        finally:
            connection.close()

    def good(self, method, path, data=None, status=200, msg=None):
        got, body = self.ask(method, path, data)
        self.assertEqual(got, status, msg or f"{method} {path} {body}")
        return body

    def report(self, *args, msg=None):
        return self.good("POST", "/matches", match(*args), 201, msg)

    def rows(self, season=2026, more=""):
        return {row["team"]: row for row in self.good("GET", f"/table?season={season}{more}")["rows"]}

    def results(self, season=2026, more="", team="kestrels"):
        row = self.rows(season, more)[team]
        return row["played"], row["points"], row["legs"]

    def ranking(self, season=2026):
        return self.good("GET", f"/players?season={season}")["players"]

    def day(self, day):
        return [(found["home"], found["away"]) for found in self.good("GET", f"/days/{day}")["matches"]]

    def filed(self):
        found = json.loads((self.folder / "matches.json").read_text(encoding="utf-8"))["matches"].values()
        return sorted((entry["season"], entry["home"], entry["away"], *entry["legs"]) for entry in found)

    def command(self, *args):
        run = subprocess.run([sys.executable, "-m", "league", args[0], "--data", str(self.folder), *map(str, args[1:])],
                             capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertNotIn("Traceback", run.stderr)
        return run.returncode, run.stdout, run.stderr

    def sheet(self, *lines):
        path = self.folder.parent / "sheet.csv"
        path.write_text("\n".join(["played;home;away;legs;player;team;points;darts", *lines]) + "\n", encoding="utf-8")
        return self.command("import", path)


class Causes(League):
    def test_a_new_season_leaves_the_last_one_alone(self):
        self.report("kestrels", "otters", LAST, (5, 1))
        self.report("kestrels", "otters", THIS, (1, 5))
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (1, 0, "1:5")))

    def test_lost_match_is_back_after_the_update(self):
        self.left_by_the_old_version(line("report", match(played=LAST)), line("report", match(played=THIS, legs=(1, 5))))
        self.serve()
        self.assertEqual(self.filed(), [(2025, "kestrels", "otters", 5, 1), (2026, "kestrels", "otters", 1, 5)])
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:1"), (1, 0, "1:5")))

    def test_match_that_was_reported_twice_counts_once(self):
        self.left_by_the_old_version(line("report", match(played=LAST, legs=(5, 1))), line("report", match(played=THIS, legs=(1, 5))),
                                     line("report", match(played=LAST, legs=(5, 2))))
        self.assertEqual((self.results(2025), self.results(2026)), ((1, 2, "5:2"), (1, 0, "1:5")))

    def test_old_link_shows_the_newest_match(self):
        self.left_by_the_old_version(line("report", match(played=LAST)), line("report", match(played=THIS, legs=(1, 5))))
        self.assertEqual(self.good("GET", "/matches/kestrels-otters")["played"], THIS)
        self.report("kestrels", "otters", "2026-11-06T20:00:00+01:00", (3, 3))
        self.assertEqual(self.good("GET", "/matches/kestrels-otters")["legs"], [3, 3])

    def test_correction_shows_at_once(self):
        made = self.report("kestrels", "otters", THIS, (1, 5), player("Jo Hale", "kestrels", 1500, 90))
        self.assertEqual((self.results(), round(self.ranking()[0]["average"])), ((1, 0, "1:5"), 50))
        self.good("PUT", f"/matches/{made['id']}", {"legs": [5, 1], "players": [player("Jo Hale", "kestrels", 1800, 90)]})
        self.assertEqual((self.results(), round(self.ranking()[0]["average"])), ((1, 2, "5:1"), 60))

    def test_etag_changes_with_the_answer(self):
        made = self.report("kestrels", "otters", THIS, (1, 5))
        self.good("GET", "/table?season=2026")
        tag = self.tag
        self.assertEqual(self.ask("GET", "/table?season=2026", tag=tag), (304, None))
        self.good("PUT", f"/matches/{made['id']}", {"legs": [5, 1]})
        self.assertEqual(self.ask("GET", "/table?season=2026", tag=tag)[0], 200)

    def test_all_points_by_all_darts(self):
        self.report("kestrels", "otters", THIS, (5, 1), player("Jo Hale", "kestrels", 1503, 75))
        self.report("kestrels", "herons", THIS, (5, 1), player("Jo Hale", "kestrels", 320, 20), player("Sam Lund", "herons", 1650, 90))
        self.assertEqual([(entry["name"], entry["darts"]) for entry in self.ranking()], [("Jo Hale", 95), ("Sam Lund", 90)])
        self.assertAlmostEqual(self.ranking()[0]["average"], 57.57)
        self.assertAlmostEqual(self.rows()["kestrels"]["average"], 57.57)

    def test_exact_averages_decide(self):
        self.report("kestrels", "otters", THIS, (5, 1), player("Zoe Quist", "kestrels", 20074, 1000), player("Ana Reis", "otters", 20073, 1000))
        self.assertEqual([(entry["name"], entry["rank"]) for entry in self.ranking()], [("Zoe Quist", 1), ("Ana Reis", 2)])

    def test_shown_with_two_decimals_half_up(self):
        self.report("kestrels", "otters", THIS, (5, 1), player("Jo Hale", "kestrels", 12025, 600))
        self.assertAlmostEqual(self.ranking()[0]["average"], 60.13, places=6)

    def test_quarter_past_midnight_is_the_new_day(self):
        self.left_by_the_old_version(line("report", match(played="2026-03-06T23:15:00Z")))
        self.assertEqual((self.day("2026-03-06"), self.day("2026-03-07")), ([], [("kestrels", "otters")]))
        self.assertEqual(self.report("kestrels", "herons", "2026-03-06T23:15:00Z")["day"], "2026-03-07")
        self.assertEqual(self.report("otters", "herons", "2026-03-06T22:30:00Z")["day"], "2026-03-06")


class Newspaper(League):
    def setUp(self):
        super().setUp()
        self.first = self.report("kestrels", "otters", "2026-03-06T20:00:00+01:00", (5, 1), player("Jo Hale", "kestrels", 1226, 60))
        self.report("herons", "kestrels", "2026-03-08T20:00:00+01:00", (5, 1))
        self.report("otters", "kestrels", "2026-03-09T20:00:00+01:00", (5, 1))

    def test_up_to_and_including_the_day(self):
        self.assertEqual([self.results(more=f"&until=2026-03-{day}")[0] for day in ("05", "06", "07", "08", "09")], [0, 1, 1, 2, 3])
        self.good("PUT", f"/matches/{self.first['id']}", {"legs": [2, 4]})
        self.assertEqual(self.results(more="&until=2026-03-06"), (1, 0, "2:4"))

    def test_form_until_in_the_answer(self):
        self.assertEqual(self.good("GET", "/table?season=2026&until=2026-03-06")["until"], "2026-03-06")

    def test_form_open_in_the_answer(self):
        self.assertEqual([self.good("GET", f"/table?season=2026&until=2026-03-{day}")["open"] for day in ("05", "08")], [6, 4])

    def test_form_error_for_a_day_that_cannot_be_read(self):
        self.assertEqual(self.ask("GET", "/table?season=2026&until=soon"), (422, {"error": "until must be a day such as 2026-03-08"}))

    def test_form_error_for_a_day_outside_the_season(self):
        self.assertEqual(self.ask("GET", "/table?season=2026&until=2026-08-01"), (422, {"error": "2026-08-01 is not in season 2026"}))

    def sheet_lines(self, day="2026-03-06"):
        return self.good("GET", f"/table.csv?season=2026&until={day}").splitlines()

    def test_form_first_line_for_the_layout_program(self):
        self.assertEqual(self.sheet_lines()[0], "place;team;matches;points;legs;average")

    def test_form_line_of_a_team_for_the_layout_program(self):
        self.assertEqual(self.sheet_lines()[1:], ["1;Kestrels;1;2;5:1;61,30", "2;Herons;0;0;0:0;0,00", "3;Otters;1;0;1:5;0,00"])

    def test_form_type_for_the_layout_program(self):
        self.sheet_lines()
        self.assertEqual(self.headers["Content-Type"].replace(" ", "").lower(), "text/csv;charset=utf-8")

    def test_form_name_of_the_download(self):
        self.sheet_lines("2026-03-08")
        self.assertRegex(self.headers.get("Content-Disposition", ""), r"""(?i)^attachment\s*;(?:.*;)?\s*filename(?:\*\s*=\s*utf-8'[^']*'|\s*=\s*"?)table-2026-03-08\.csv"?\s*(?:;|$)""")

    def test_form_first_line_of_the_command(self):
        self.assertEqual(self.command("table", "--season", 2026, "--until", "2026-03-08")[1].splitlines()[0], "Season 2026, up to 8 March 2026")

    def test_form_last_line_of_the_command(self):
        self.assertEqual(self.command("table", "--season", 2026, "--until", "2026-03-08")[1].splitlines()[-1], "open: 4")


class Phones(League):
    def test_form_day_of_the_correction(self):
        self.left_by_the_old_version(line("report", match(played=THIS)), line("report", match("herons", "otters"), pair="herons-otters"),
                                     line("correct", {"legs": [4, 2]}, at="2026-03-08T10:00:00+00:00"))
        self.assertEqual([self.good("GET", f"/matches/{pair}")["corrected"] for pair in ("kestrels-otters", "herons-otters")], ["2026-03-08", None])

    def test_form_id_of_a_match_that_is_there(self):
        made = self.report()
        status, body = self.ask("POST", "/matches", match(legs=(1, 5)))
        self.assertEqual((status, sorted(body), body.get("id")), (409, ["error", "id"], made["id"]))

    def test_form_last_line_of_an_import(self):
        _, out, err = self.sheet("2026-03-06 20:00;kestrels;otters;5:1;Jo Hale;kestrels;1503;75", "2026-03-06 20:00;kestrels;otters;5:1;Ana Reis;otters;1220;78",
                               "2026-03-07 20:00;owls;otters;5:1;Jo Hale;owls;1503;75", "2026-03-08 20:00;herons;otters;5:1;Sam Lund;herons;1503;75")
        self.assertIn("imported 2, refused 1", [text.splitlines()[-1] for text in (out, err) if text.strip()])
