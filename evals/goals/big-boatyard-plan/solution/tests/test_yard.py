import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from yard import YardError, load, make_plan

PROJECT = Path(__file__).resolve().parent.parent
CREW = [{"name": "Ada", "skills": ["wood", "paint"]}, {"name": "Ben", "skills": ["wood"]}]


def job(name, hours, skill="wood", **more):
    return {"id": name, "boat": "Merle", "title": name.upper(), "skill": skill, "hours": hours, **more}


class YardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "work.json"

    def write(self, *jobs, **more):
        self.path.write_text(json.dumps({"crew": CREW, "jobs": jobs, **more}))

    def yard(self, command, *more):
        run = subprocess.run([sys.executable, "-m", "yard", command, str(self.path), *more], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        return run.returncode, run.stdout, run.stderr

    def plan(self, *jobs, **more):
        self.write(*jobs, **more)
        code, out, err = self.yard("plan", "--from", "2026-03-02")
        self.assertEqual(code, 0, err)
        return [" ".join(line.split()[1:6]) for line in out.splitlines()]


class Planning(YardTest):
    def test_who_is_finished_first(self):
        self.assertEqual(self.plan(job("a", 6), job("b", 4), job("c", 4)), ["2 Mar 08-14 Ada a", "2 Mar 08-12 Ben b", "2 Mar 12-16 Ben c"])

    def test_gaps_are_used(self):
        found = self.plan(job("a", 2, rank=1), job("b", 4, "paint", after=["x"], rank=2), job("x", 10, rank=1), job("c", 6, "paint"))
        self.assertIn("2 Mar 10-16 Ada c", found)

    def test_nights_weekends_and_closed_days(self):
        self.assertEqual(self.plan(job("a", 34, "paint"), closed=["2026-03-05"]),
                         ["2 Mar 08-16 Ada a", "3 Mar 08-16 Ada a", "4 Mar 08-16 Ada a", "6 Mar 08-16 Ada a", "9 Mar 08-10 Ada a"])

    def test_what_is_planned_stays(self):
        found = self.plan(job("a", 6, "paint", rank=1), job("b", 2, "paint", rank=2), job("c", 2, "paint", rank=3, due="2026-03-02"))
        self.assertEqual(found, ["2 Mar 08-14 Ada a", "2 Mar 14-16 Ada b", "3 Mar 08-10 Ada c"])

    def test_waits_for_all(self):
        found = self.plan(job("a", 5), job("b", 3), job("c", 1, "paint", after=["a", "b"], rank=1))
        self.assertEqual(found[-1], "2 Mar 13-14 Ada c")

    def test_order(self):
        found = self.plan(job("d", 1, "paint"), job("c", 1, "paint", due="2026-03-09"), job("b", 1, "paint", due="2026-03-06"), job("a", 1, "paint", rank=6))
        self.assertEqual([line.split()[-1] for line in found], ["b", "c", "d", "a"])


class Output(YardTest):
    def test_json_and_library(self):
        self.write(job("a", 10, "paint"))
        self.assertEqual(json.loads(self.yard("plan", "--from", "2026-03-02", "--json")[1]),
                         {"from": "2026-03-02", "jobs": [{"id": "a", "who": "Ada", "parts": [{"day": "2026-03-02", "from": 8, "to": 16},
                                                                                         {"day": "2026-03-03", "from": 8, "to": 10}]}]})
        planned = make_plan(load(self.path), date(2026, 3, 2)).jobs["a"]
        self.assertEqual((planned.who, planned.start, planned.end), ("Ada", datetime(2026, 3, 2, 8), datetime(2026, 3, 3, 10)))

    def test_late(self):
        self.write(job("a", 9, "paint", due="2026-03-02"), job("b", 7, "paint", due="2026-03-03"))
        self.assertEqual(self.yard("late", "--from", "2026-03-02"), (3, "a: due Mon 2 Mar, ends Tue 3 Mar\n", ""))
        self.assertEqual(self.yard("late", "--from", "2026-02-27"), (0, "", ""))

    def test_load(self):
        self.write(job("a", 44, "paint"), closed=["2026-03-06"])
        self.assertEqual(self.yard("load", "--from", "2026-03-03", "--weeks", "2")[1],
                         "Ada  week 10  24 of 32\nBen  week 10  0 of 32\nAda  week 11  20 of 40\nBen  week 11  0 of 40\n")


class Files(YardTest):
    def test_problems(self):
        self.write(job("a", 0), job("b", 1, "glass"), job("c", 1, after=["d"]), job("e", 1, after=["f"]), job("f", 1, after=["e"]))
        code, out, _ = self.yard("check")
        self.assertEqual((code, [line.split(": ")[1] for line in out.splitlines()]), (1, ["job a", "job b", "job c", "job e", "job f"]))
        self.assertEqual(self.yard("plan", "--from", "2026-03-02")[::2], (1, out))
        self.assertRaises(YardError, load, self.path)

    def test_older_form(self):
        self.path.write_text(json.dumps({"crew": {"Ada": "wood, paint"}, "jobs": [job("a", "3h"), {**job("b", 1, "paint"), "needs": ["a"], "rank": 1}]}))
        self.assertEqual([line.split()[-3] for line in self.yard("plan", "--from", "2026-03-02")[1].splitlines()], ["a", "b"])

    def test_files_that_are_no_job_files(self):
        self.path.write_text("{")
        code, out, _ = self.yard("check")
        self.assertEqual((code, out.startswith(f"{self.path}: line 1: ")), (1, True))
        self.path = self.path.with_name("none.json")
        self.assertEqual(self.yard("plan", "--from", "2026-03-02")[:2], (1, ""))
        self.assertEqual(self.yard("plan", "--from", "Monday")[0], 2)

    def test_the_files_we_have(self):
        for path in (PROJECT / "work").glob("*.json"):
            make_plan(load(path), date(2026, 3, 2))


class RealLife(YardTest):
    def test_away_and_together(self):
        crew = [{"name": "Ada", "skills": ["wood"], "away": ["2026-03-02 10-12", "2026-03-03/2026-03-04"]}, {"name": "Ben", "skills": ["wood"]}]
        self.assertEqual(self.plan(job("a", 8, people=2), crew=crew), ["2 Mar 08-10 Ada, Ben", "2 Mar 12-16 Ada, Ben", "5 Mar 08-10 Ada, Ben"])
        self.assertEqual(self.yard("load", "--from", "2026-03-02")[1], "Ada  week 10  8 of 22\nBen  week 10  8 of 40\n")

    def test_places_and_who(self):
        jobs = [job("a", 9, "paint", place="slip"), job("b", 1, place="slip", boat="Tern", who="Ben"), job("c", 1, place="slip", who=["Ben"])]
        self.assertEqual(self.plan(*jobs, places={"slip": 1}), ["2 Mar 08-16 Ada a", "2 Mar 08-09 Ben c", "3 Mar 08-09 Ada a", "3 Mar 09-10 Ben b"])

    def test_dry_fixed_done_left(self):
        jobs = [job("a", 6, "paint", left=2, dry=30), job("b", 1, after=["a"]), job("c", 1, "paint", fixed="2026-03-02 08"),
                job("d", 5, done=True, dry=99, boat="Tern"), job("e", 1, after=["d"])]
        self.assertEqual(self.plan(*jobs), ["2 Mar 08-09 Ada c", "2 Mar 08-09 Ben e", "2 Mar 09-11 Ada a", "4 Mar 08-09 Ada b"])
        self.assertEqual(self.yard("boats", "--from", "2026-03-02")[1], "Merle: ready Wed 4 Mar 09:00\nTern: done\n")
        code, out, err = self.yard("plan", "--from", "2026-03-02 09")
        self.assertEqual((code, out, err.split(": ")[1]), (1, "", "job c"))
        self.write(job("a", 1), job("b", 1, after=["a"], fixed="2026-03-02 08"))
        self.assertEqual(self.yard("plan", "--from", "2026-03-02")[0], 1)

    def test_from_an_hour(self):
        self.write(job("a", 6))
        self.assertIn('"from": "2026-03-02 11"', self.yard("plan", "--from", "2026-03-02 11", "--json")[1])
        self.assertEqual(make_plan(load(self.path), datetime(2026, 3, 2, 11)).jobs["a"].end, datetime(2026, 3, 3, 9))

    def test_new_problems(self):
        jobs = [job("a", 1, place="x"), job("b", 1, people=3), job("c", 1, who=["Ada", "Ben"]), job("d", 1, who="Eve"), job("e", 1, "paint", who="Ben"),
                job("f", 1, left=2), job("g", 1, dry=-1), job("h", 1, fixed="soon"), job("i", 1, people=0)]
        self.write(*jobs, crew=[{**CREW[0], "away": ["2026-03-05/2026-03-04"]}, CREW[1]])
        found = [line.split(": ")[1] for line in self.yard("check")[1].splitlines()]
        self.assertEqual(sorted(found), ["job a", "job b", "job c", "job d", "job e", "job f", "job g", "job h", "job i", "person Ada"])
