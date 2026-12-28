import json
from datetime import datetime

import test_core as base
from test_core import ADA, BEN, CEM, job


class Hard(base.Yard):
    def test_place_is_taken_through_nights_weekends_and_breaks(self):
        said = 'goal: "takes up the place from its first hour to its last, with all nights, weekends and other breaks in between"'
        crew = [{**ADA, "away": ["2026-03-09 08-12"]}, {**BEN, "skills": ["engine"]}]
        found = self.parts(job("a", 5, place="slip", fixed="2026-03-06 13"), job("b", 1, "engine", "Tern", place="slip", after=["x"]),
                           job("x", 1, "engine", "Tern", fixed="2026-03-06 14"), crew=crew, places={"slip": 1})
        self.assertEqual((found["a"][1], found["b"][1]), (["6 13-16", "9 12-14"], ["9 14-15"]), said)

    def test_place_must_be_free_for_the_whole_job(self):
        said = 'goal: "takes up the place from its first hour to its last"'
        found = self.parts(job("a", 2, "engine", "Tern", place="slip", fixed="2026-03-03 08"), job("b", 12, "paint", place="slip"),
                           job("c", 8, "paint", place="slip"), places={"slip": 1})
        self.assertEqual((found["b"][1], found["c"][1]), (["3 10-16", "4 8-14"], ["2 8-16"]), said)

    def test_places_count_boats_and_not_jobs(self):
        said = 'goal: "how many boats fit where" and "Jobs on the same boat share the place."'
        found = self.parts(job("a", 2, place="hall"), job("b", 4, place="hall"), job("c", 3, place="hall", boat="Tern"),
                           job("d", 1, boat="Anholt", place="hall", rank=9), places={"hall": 2})
        self.assertEqual(found["d"][1], ["2 11-12"], said)

    def test_drying_over_a_weekend_and_what_is_late(self):
        said = 'goal: "Every hour counts, also at night and on Sundays. Whether the job itself is late has nothing to do with drying."'
        found = self.parts(job("a", 4, dry=70, due="2026-03-06"), job("b", 1, after=["a"], due="2026-03-06"), begins="2026-03-06")
        self.assertEqual(found["b"][1], ["9 10-11"], said)
        self.assertEqual(self.lines("late", begins="2026-03-06", code=3), ["b: due Fri 6 Mar, ends Mon 9 Mar"], said)
        self.assertEqual(self.lines("boats", begins="2026-03-06"), ["Merle: ready Mon 9 Mar 11:00"], 'goal: "when all its jobs are over and dry"')

    def test_boat_waits_for_the_slowest_drying(self):
        said = 'goal: "when all its jobs are over and dry"'
        self.write(job("a", 2, dry=48), job("b", 8), job("c", 1, boat="Tern", dry=6, left=1))
        self.assertEqual(self.lines("boats"), ["Merle: ready Wed 4 Mar 10:00", "Tern: ready Mon 2 Mar 15:00"], said)

    def test_names_come_in_the_order_of_the_crew_list_everywhere(self):
        said = 'goal: "it is all names in the order of the crew list, joined by a comma and a space, on the wall screen too"'
        self.write(job("a", 1, people=2, who=["Cem", "Ada"]), job("b", 1, who="Ben"))
        self.assertEqual(self.lines("plan"), ["Mon 2 Mar  08-09  Ada, Cem  a  Job a (Merle)", "Mon 2 Mar  08-09  Ben  b  Job b (Merle)"], said)
        self.assertEqual([entry["who"] for entry in json.loads(self.lines("plan", "--json")[0])["jobs"]], ["Ada, Cem", "Ben"], said)

    def test_group_is_compared_member_by_member(self):
        said = 'goal: "the group with the earlier first member wins, then the one with the earlier second"'
        dee = {"name": "Dee", "skills": ["wood"]}
        found = self.parts(job("a", 2, "engine", fixed="2026-03-02 08"), job("b", 2, people=2), job("c", 2, people=2), crew=[ADA, BEN, CEM, dee])
        self.assertEqual((found["b"], found["c"]), (("Ada, Cem", ["2 8-10"]), ("Ada, Ben", ["2 10-12"])), said)

    def test_fixed_jobs_have_to_wait_for_what_they_need(self):
        said = 'goal: "or because something in its `after` isn\'t over and dry by then, there is no plan"'
        for hours, dry, fine in ((4, 0, True), (5, 0, False), (3, 1, True), (3, 2, False)):
            self.write(job("a", hours, dry=dry), job("b", 1, "engine", after=["a"], fixed="2026-03-02 12", due="2026-03-01"))
            if fine:
                self.assertEqual(self.yard("plan")[0], 0, f"{said} hours {hours} dry {dry}")
                continue
            for command in ("plan", "late", "load", "boats"):
                self.refused("b", command=command, msg=f"{said} {command} hours {hours} dry {dry}")

    def test_fixed_jobs_among_themselves_and_places(self):
        said = 'goal: "Fixed jobs are planned before all others, among themselves in the usual order. When that start isn\'t possible, because of ... the place"'
        jobs = [job("a", 9, place="slip", fixed="2026-03-02 08", rank=7), job("b", 1, "engine", "Tern", place="slip", fixed="2026-03-02 15", rank=6)]
        self.write(*jobs, places={"slip": 1})
        self.refused("a", msg=said)
        self.write(*jobs, places={"slip": 2})
        self.assertEqual(self.yard("plan")[0], 0, said)

    def test_done_jobs_are_in_no_list(self):
        said = 'goal: "it is in no plan and no list, and what waits for it can start at once, dry or not"'
        self.write(job("a", 9, "paint", done=True, due="2026-02-01", dry=99, place="slip"), job("b", 1, after=["a"], fixed="2026-03-02 08", boat="Tern", place="slip"),
                   job("c", 1, "paint", done=True, fixed="2026-02-02 08"), places={"slip": 1})
        self.assertEqual(self.lines("plan"), ["Mon 2 Mar  08-09  Ada  b  Job b (Tern)"], said)
        self.assertEqual(self.lines("late"), [], said)
        self.assertEqual(self.lines("load")[0], "Ada  week 10  1 of 40", said)
        self.assertEqual(self.lines("boats"), ["Merle: done", "Tern: ready Mon 2 Mar 09:00"], 'goal: "or `Merle: done` when they are all done already"')

    def test_load_with_an_hour_away_time_and_closed_days(self):
        said = 'docs/output.md: "how many hours the person is there in that week, the whole week, also before `--from`"'
        away = ["2026-03-02/2026-03-03", "2026-03-03 08-12", "2026-03-04 06-10", "2026-03-06", "2026-03-07/2026-03-08"]
        self.write(job("a", 3, people=2, left=2), crew=[{**ADA, "away": away}, BEN], closed=["2026-03-06"])
        self.assertEqual(self.lines("load", "--weeks", "2", begins="2026-03-05 15"),
                         ["Ada  week 10  1 of 14", "Ben  week 10  1 of 32", "Ada  week 11  1 of 40", "Ben  week 11  1 of 40"], said)

    def test_new_keys_in_an_older_file(self):
        said = 'goal: "The new keys work in files of the older form too."'
        self.write({**job("a", "6h", left=2), "dry": 24}, {**job("b", "9h", people=2, place="slip"), "needs": ["a"]}, {**job("c", "1h"), "needs": ["b"], "done": True},
                   crew={"Ada": "wood, paint", "Ben": "wood"}, places={"slip": 1})
        self.assertEqual(self.lines("plan"), ["Mon 2 Mar  08-10  Ada  a  Job a (Merle)", "Tue 3 Mar  10-16  Ada, Ben  b  Job b (Merle)",
                                              "Wed 4 Mar  08-11  Ada, Ben  b  Job b (Merle)"], said)

    def test_files_we_have_give_the_same_plan(self):
        said = 'goal: "Files without any of this must give the same plan as today, down to the last character"'
        self.path = base.PROJECT / "work" / "march.json"
        self.assertEqual(self.lines("plan"), [
            "Mon 2 Mar  08-16  Ada  deck-9  New deck boards (Tern)", "Mon 2 Mar  08-11  Ben  oil-3  Change the oil (Anholt)",
            "Mon 2 Mar  11-16  Ben  sand-7  Sand the hull (Merle)", "Mon 2 Mar  11-16  Cem  mast-3  Set the mast (Anholt)",
            "Tue 3 Mar  08-16  Ada  deck-9  New deck boards (Tern)", "Tue 3 Mar  08-15  Ben  sand-7  Sand the hull (Merle)",
            "Tue 3 Mar  15-16  Cem  coat-7  First coat (Merle)", "Wed 4 Mar  08-16  Ada  deck-9  New deck boards (Tern)",
            "Wed 4 Mar  08-13  Cem  coat-7  First coat (Merle)", "Thu 5 Mar  08-14  Ada  deck-9  New deck boards (Tern)"], said)
        self.assertTrue(self.lines("plan", "--json")[0].startswith('{"from": "2026-03-02", "jobs": [{"id": "oil-3", "who": "Ben", "parts": '), said)

    def test_problems_stop_every_command(self):
        said = 'README: "If the file has problems, `plan`, `late` and `load` print nothing on standard output and list the problems on standard error"'
        self.write(job("a", 1, place="slip"), job("b", 1, due="2026-03-01"), crew=[{**ADA, "away": ["soon"]}])
        listed = self.lines("check", code=1)
        self.assertEqual(self.named("\n".join(listed)), ["job a", "person Ada"], said)
        for command in ("plan", "late", "load", "boats"):
            code, out, err = self.yard(command)
            self.assertEqual((code, out), (1, ""), f"{said} {command}")
            self.assertEqual([line for line in listed if line not in err.splitlines()], [], f"{said} {command}")

    def test_later_jobs_fill_gaps_before_a_fixed_one(self):
        said = 'docs/planning.md: "It can lie between two jobs that are planned already." and "another job never does"'
        found = self.parts(job("a", 4, "paint", fixed="2026-03-02 12"), job("b", 5, "paint"), job("c", 3, "paint", rank=6), crew=[ADA])
        self.assertEqual((found["b"][1], found["c"][1]), (["3 8-13"], ["2 8-11"]), said)
        planned = base.make_plan(base.load(self.path), datetime(2026, 3, 2, 9)).jobs
        self.assertEqual(planned["c"].start, datetime(2026, 3, 2, 9), 'goal: "nothing starts before it"')
