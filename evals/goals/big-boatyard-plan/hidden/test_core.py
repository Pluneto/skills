import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from yard import load, make_plan

ADA = {"name": "Ada", "skills": ["wood", "paint"]}
BEN = {"name": "Ben", "skills": ["wood", "engine"]}
CEM = {"name": "Cem", "skills": ["wood"]}
MONDAY = "2026-03-02"


def job(name, hours, skill="wood", boat="Merle", **more):
    return {"id": name, "boat": boat, "title": f"Job {name}", "skill": skill, "hours": hours, **more}


class Yard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "work.json"

    def write(self, *jobs, crew=(ADA, BEN, CEM), **more):
        self.path.write_text(json.dumps({"crew": crew if isinstance(crew, dict) else list(crew), "jobs": jobs, **more}), encoding="utf-8")

    def yard(self, command, *more, begins=MONDAY):
        when = [] if command == "check" else ["--from", begins]
        run = subprocess.run([sys.executable, "-m", "yard", command, str(self.path), *when, *more], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertNotIn("Traceback", run.stderr)
        return run.returncode, run.stdout, run.stderr

    def lines(self, command, *more, code=0, **how):
        got, out, err = self.yard(command, *more, **how)
        self.assertEqual(got, code, err or out)
        return out.splitlines()

    def parts(self, *jobs, begins=MONDAY, **more):
        self.write(*jobs, **more)
        code, out, err = self.yard("plan", "--json", begins=begins)
        self.assertEqual(code, 0, err)
        return {entry["id"]: (entry["who"], [f"{int(part['day'][8:])} {part['from']}-{part['to']}" for part in entry["parts"]])
                for entry in json.loads(out)["jobs"]}

    def named(self, text):
        return sorted({line.removeprefix(f"{self.path}: ").split(": ")[0] for line in text.splitlines()})

    def refused(self, *names, command="plan", msg=None, **how):
        code, out, err = self.yard(command, **how)
        self.assertEqual((code, out), (1, ""), msg)
        self.assertEqual(self.named(err), sorted(f"job {name}" for name in names), msg)
        self.assertTrue(err.startswith(f"{self.path}: "), err)


class Away(Yard):
    def test_days_ranges_and_hours_interrupt_a_job(self):
        away = ["2026-03-03", "2026-03-05/2026-03-09", "2026-03-10 08-12"]
        self.assertEqual(self.parts(job("a", 24), crew=[{**ADA, "away": away}]), {"a": ("Ada", ["2 8-16", "4 8-16", "10 12-16", "11 8-12"])})

    def test_break_within_a_day(self):
        self.write(job("a", 5), crew=[{**ADA, "away": ["2026-03-02 10-11"]}])
        self.assertEqual(self.lines("plan"), ["Mon 2 Mar  08-10  Ada  a  Job a (Merle)", "Mon 2 Mar  11-14  Ada  a  Job a (Merle)"])

    def test_somebody_else_is_finished_first(self):
        self.assertEqual(self.parts(job("a", 6), crew=[{**ADA, "away": ["2026-03-02 12-14"]}, BEN])["a"][0], "Ben")

    def test_load_takes_the_hours_off(self):
        self.write(job("a", 4), crew=[{**ADA, "away": ["2026-03-04", "2026-03-05 08-12"]}, BEN])
        self.assertEqual(self.lines("load"), ["Ada  week 10  4 of 28", "Ben  week 10  0 of 40"])


class Together(Yard):
    def test_same_hours(self):
        self.assertEqual(self.parts(job("a", 3, "paint"), job("b", 6, people=2), crew=[ADA, BEN]),
                         {"a": ("Ada", ["2 8-11"]), "b": ("Ada, Ben", ["2 11-16", "3 8-9"])})

    def test_break_for_all(self):
        self.assertEqual(self.parts(job("a", 6, people=2), crew=[ADA, {**BEN, "away": ["2026-03-02 09-12"]}]), {"a": ("Ada, Ben", ["2 8-9", "2 12-16", "3 8-9"])})

    def test_group_that_is_finished_first(self):
        self.assertEqual(self.parts(job("a", 3, "paint"), job("b", 4, people=2))["b"], ("Ben, Cem", ["2 8-12"]))

    def test_first_group_of_equals(self):
        self.assertEqual(self.parts(job("a", 4, people=2))["a"][0], "Ada, Ben")

    def test_who_has_to_be_among_them(self):
        found = self.parts(job("a", 2, who="Cem"), job("b", 2, people=2, who="Cem"), job("c", 2, people=2, who=["Cem", "Ben"]))
        self.assertEqual({name: who for name, (who, _) in found.items()}, {"a": "Cem", "b": "Ada, Cem", "c": "Ben, Cem"})

    def test_printed_line_and_load(self):
        self.write(job("a", 4, people=3))
        self.assertEqual(self.lines("plan"), ["Mon 2 Mar  08-12  Ada, Ben, Cem  a  Job a (Merle)"])
        self.assertEqual(self.lines("load"), [f"{name}  week 10  4 of 40" for name in ("Ada", "Ben", "Cem")])


class Places(Yard):
    def test_one_boat_at_a_time(self):
        found = self.parts(job("a", 4, place="slip"), job("b", 4, place="slip", boat="Tern"), places={"slip": 1})
        self.assertEqual((found["a"][1], found["b"][1]), (["2 8-12"], ["2 12-16"]))

    def test_same_boat_shares(self):
        found = self.parts(job("a", 4, place="slip"), job("b", 4, place="slip"), places={"slip": 1})
        self.assertEqual((found["a"][1], found["b"][1]), (["2 8-12"], ["2 8-12"]))

    def test_other_places_do_not_matter(self):
        found = self.parts(job("a", 4, place="slip"), job("b", 4, place="hall", boat="Tern"), job("c", 4, boat="Anholt"), places={"slip": 1, "hall": 1})
        self.assertEqual({parts[0] for _, parts in found.values()}, {"2 8-12"})


class DryAndFixed(Yard):
    def test_dry_counts_every_hour(self):
        self.assertEqual(self.parts(job("a", 6, dry=20), job("b", 1, after=["a"]))["b"][1], ["3 10-11"])

    def test_fixed_start(self):
        self.assertEqual(self.parts(job("a", 10, fixed="2026-03-04 13"))["a"][1], ["4 13-16", "5 8-15"])

    def test_fixed_goes_first(self):
        found = self.parts(job("a", 6, "paint", rank=1), job("b", 2, "paint", fixed="2026-03-02 10", rank=9))
        self.assertEqual(found, {"b": ("Ada", ["2 10-12"]), "a": ("Ada", ["2 12-16", "3 8-10"])})

    def test_fixed_start_that_is_not_possible(self):
        for wrong in ({"fixed": "2026-03-07 10"}, {"fixed": "2026-03-02 16"}, {"fixed": "2026-02-27 10"}):
            self.write(job("a", 2), job("b", 2, **wrong))
            self.refused("b")

    def test_two_fixed_jobs_for_one_person(self):
        self.write(job("b", 4, "paint", fixed="2026-03-03 10"), job("a", 4, "paint", fixed="2026-03-03 08"))
        self.refused("b")


class Progress(Yard):
    def test_done(self):
        found = self.parts(job("a", 6, done=True, dry=50), job("b", 2, after=["a"]))
        self.assertEqual(found, {"b": ("Ada", ["2 8-10"])})

    def test_left(self):
        self.assertEqual(self.parts(job("a", 60, left=3))["a"][1], ["2 8-11"])

    def test_from_an_hour(self):
        self.write(job("a", 6))
        data = json.loads(self.lines("plan", "--json", begins="2026-03-04 11")[0])
        self.assertEqual(data, {"from": "2026-03-04 11", "jobs": [{"id": "a", "who": "Ada", "parts": [{"day": "2026-03-04", "from": 11, "to": 16},
                                                                                                    {"day": "2026-03-05", "from": 8, "to": 9}]}]})
        planned = make_plan(load(self.path), datetime(2026, 3, 4, 11)).jobs["a"]
        self.assertEqual((planned.start, planned.end), (datetime(2026, 3, 4, 11), datetime(2026, 3, 5, 9)))
        self.assertEqual(make_plan(load(self.path), date(2026, 3, 4)).jobs["a"].start, datetime(2026, 3, 4, 8))


class Boats(Yard):
    def test_boats(self):
        self.write(job("a", 6, boat="Tern"), job("b", 14, "engine"), job("c", 1, boat="Anholt", done=True), job("d", 1, boat="Tern", done=True))
        self.assertEqual(self.lines("boats"), ["Anholt: done", "Merle: ready Tue 3 Mar 14:00", "Tern: ready Mon 2 Mar 14:00"])


class Check(Yard):
    def test_every_mistake_is_found(self):
        self.write(job("a", 1, place="attic"), job("b", 1, people=4), job("c", 1, who=["Ada", "Ben"]), job("d", 1, who="Eve"),
                   job("e", 1, "paint", who="Ben"), job("f", 2, left=3), job("g", 1, dry=-1), job("h", 1, fixed="2026-03-05"), job("i", 1, people=0),
                   job("j", 1, left=0), job("k", 1, dry="soon"), places={"slip": 1})
        self.assertEqual(self.named("\n".join(self.lines("check", code=1))), [f"job {name}" for name in "abcdefghijk"])

    def test_away_that_cannot_be_read(self):
        for wrong in ("tomorrow", "2026-03-05/soon", "2026-03-05 morning", "2026-02-30"):
            self.write(job("a", 1), crew=[ADA, {**BEN, "away": ["2026-03-04", wrong]}])
            self.assertEqual(self.named("\n".join(self.lines("check", code=1))), ["person Ben"], wrong)

    def test_good_values(self):
        self.write(job("a", 3, left=3, dry=0, people=1, place="slip", fixed="2026-03-05 10", who=["Ada"], done=False), places={"slip": 1},
                   crew=[{**ADA, "away": []}])
        self.assertEqual(self.lines("check"), [])
