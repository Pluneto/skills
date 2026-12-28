import json
import time
import unittest

from house import DATA, House


class Hard(House):
    def test_first_programs_start_together(self):
        big = {"places": [{"place": "Depot / Hall", "capacity": 9000}], "objects": [{"id": f"B.{n}", "title": f"Box {n}", "place": "Depot / Hall"} for n in range(4000)]}
        self.fill(big)
        jobs = [self.start("desk", "add", f"N.{n}", "New", "Depot / Hall", "--by", "anna") for n in range(6)]
        for job in jobs:
            self.end(job)
        numbers = [one["id"] for one in self.open().objects_in("Depot")]
        self.assertEqual(numbers, [f"B.{n}" for n in range(4000)] + [f"N.{n}" for n in range(6)],
                         "'If the first two programs start together [...] nothing may be missing or double afterwards.'")
        self.assertEqual(self.places(), {"Depot": (None, 4006), "Depot / Hall": (9000, 4006)})

    def test_program_stopped_during_the_takeover(self):
        big = {"places": [{"place": "Attic"}], "objects": [{"id": f"B.{n}", "title": f"Box {n}", "place": f"Depot / Shelf {n % 50}"} for n in range(8_000)]}
        for turn, delay in enumerate((0.1, 0.15, 0.2, 0.25, 0.3, 0.4)):
            self.path = self.folder / str(turn) / "collection.json"
            self.path.parent.mkdir()
            self.fill(big)
            job = self.start("desk", "show", "B.1")
            time.sleep(delay)
            job.kill()
            job.communicate()
            promise = f"'or one is stopped during the takeover, nothing may be missing or double afterwards', stopped after {delay} seconds"
            self.assertEqual(self.places().get("Depot"), (None, 8_000), promise)
            self.assertIn("Attic", self.places(), promise)
            self.assertEqual(len(self.open().objects_in("Depot / Shelf 49")), 160, promise)

    def test_no_change_is_lost(self):
        self.open().get("A.7")
        code = [self.start("desk", "add", f"N.{n}", "New", ("Depot", "Main house")[n % 2]) for n in range(12)]
        code.append(self.start("desk", "rename-place", "Depot", "Cellar"))
        for job in code:
            self.end(job, None)
        found = self.places()
        added = sum(job.returncode == 0 for job in code[:12])
        self.assertGreaterEqual(added, 6)
        self.assertEqual(found["Cellar"][1] + found["Main house"][1], 10 + added, "'Several programs can change things at the same time. No change is lost'")

    def test_capacity_holds_when_many_add_at_once(self):
        self.open().add_place("Main house / Safe", 5)
        jobs = [self.start("desk", "add", f"N.{n}", "Coin", "Main house / Safe") for n in range(12)]
        for job in jobs:
            self.end(job, None)
        self.assertEqual(sum(job.returncode == 0 for job in jobs), 5, "'and a capacity is never exceeded because of it'")
        self.assertEqual(self.places()["Main house / Safe"], (5, 5), "'and a capacity is never exceeded because of it'")

    def test_collection_that_stays_open_sees_other_programs(self):
        mine = self.open()
        mine.get("A.7")
        self.run_program("desk", "move-place", "Depot / Shelf 2", "Main house")
        promise = "'Every call sees what other programs have changed up to then. A `Collection` can be kept open for days.'"
        self.assertEqual(mine.get("A.7")["place"], "Main house / Shelf 2", promise)
        mine.move("A.7", "Depot")
        self.run_program("desk", "add", "5", "Box", "Depot")
        self.assertEqual([one["id"] for one in mine.objects_in("Depot")], ["5", "A.7", "A.8"], promise)

    def test_old_ways_of_writing(self):
        self.fill({"objects": [{"id": "10", "title": "Vase", "place": "ÉTAGE / room 1", "loan": "Museum until the end until 2026-12-01"},
                               {"id": "9", "title": "Lamp", "place": "étage/Room 1/  Case   A"}, {"id": "8", "title": "Fork", "place": "Kitchen", "size": 3}],
                   "places": [{"place": "Étage", "capacity": 3}]})
        self.assertEqual(self.places(), {"Kitchen": (None, 3), "Étage": (3, 2), "Étage / room 1": (None, 2), "Étage / room 1 / Case A": (None, 1)},
                         "'The first one counts, and `places` comes before `objects`.'")
        self.assertEqual(self.open().get("10")["loan"], {"to": "Museum until the end", "until": "2026-12-01"},
                         "'Until 2022 a loan was a text'")
        self.open().add("7", "Cup", "ÉTAGE / ROOM 1")
        self.refused(self.open().add, "6", "Pan", "étage")
        self.assertEqual(self.place("7"), "Étage / room 1", "'Capitals make no difference'")

    def test_capitals_and_accents_in_find_and_numbers(self):
        self.open().add("Ö.12", "ÉTÉ poster", "Depot")
        self.assertEqual([[one["id"] for one in self.open().find(text)] for text in ("ete", "Sign CAFÉ", "ö.1", "bell", "%", "_")],
                         [["Ö.12"], ["1987.2"], ["Ö.12"], ["1987.12", "A.7"], [], []], "'In `find` neither capitals nor accents make a difference'")
        self.assertEqual(self.open().get("ö.12")["id"], "Ö.12", "'Capitals make no difference in numbers of objects'")
        self.refused(self.open().add, "ö.12", "Copy", "Depot")

    def test_order_of_places_and_objects(self):
        for name in ("Shelf 1", "Shelf 9 / Box 10", "Shelf 9 / Box 9", "shelf"):
            self.open().add_place(f"Depot / {name}")
        self.open().move_place("Main house", "Depot / Shelf 10")
        self.assertEqual([p["place"].removeprefix("Depot / ") for p in self.open().places()],
                         ["Depot", "shelf", "Shelf 1", "Shelf 2", "Shelf 9", "Shelf 9 / Box 9", "Shelf 9 / Box 10", "Shelf 10",
                          "Shelf 10 / Main house", "Shelf 10 / Main house / Room 3", "Shelf 10 / Main house / Room 3 / Case B"],
                         "'`places()` is sorted level by level in the same way, a place comes before what is in it.'")
        self.assertEqual([one["id"] for one in self.open().objects_in("Depot")], ["1987.2", "1987.12", "A.7", "A.8"], "'Lists of objects are sorted by number'")

    def test_objects_on_loan_go_along(self):
        promise = "'Its capacity and everything inside go along, also objects that are on loan.'"
        self.open().move_place("Main house / Room 3", "Depot")
        self.assertEqual(self.open().get("1987.12")["loan"], {"to": "City Museum", "until": "2026-12-01"}, promise)
        self.assertEqual(self.changes("1987.12"), [("Main house / Room 3 / Case B", "Depot / Room 3 / Case B", "place moved")],
                         "'There is an entry for every object whose place, as it is shown, changes'")
        self.assertEqual(self.places()["Depot / Room 3"], (10, 3), "'An object on loan keeps its space, because it comes back.'")
        self.open().bring_back("1987.12")
        self.assertEqual(self.run_program("labels", "Depot / Room 3"), ["1987.2 | Café sign | Room 3", "1987.12 | Bronze bell | Case B"], promise)

    def test_place_that_holds_too_much(self):
        self.open().add_place("Main house / Room 3", 1)
        promise = "'An object may also be moved from one shelf to another inside such a place' and 'the places it was already in do not get fuller'"
        self.open().move("1987.2", "Main house / Room 3 / Case B")
        self.open().add_place("Main house / Room 3 / Wall")
        self.open().move_place("Main house / Room 3 / Case B", "Main house / Room 3 / Wall")
        self.assertEqual(self.place("1987.2"), "Main house / Room 3 / Wall / Case B", promise)
        self.assertEqual(self.places()["Main house / Room 3"], (1, 3), promise)
        self.assertEqual(self.refused(self.open().move, "A.7", "Main house / Room 3 / Wall"), "no room in 'Main house / Room 3'")

    def test_refused_change_leaves_everything_as_it_was(self):
        self.open().move("A.7", "Depot / Shelf 10")
        self.open().add_place("Depot / Room 3")
        before = self.everything()
        for call in (("move_place", "Main house", "Main house / Room 3"), ("move_place", "Main house / Room 3", "Depot"), ("move_place", "Depot", "Main house / Room 3"),
                     ("rename_place", "Depot / Shelf 2", "SHELF 10"), ("move", "1987.12", "Depot"), ("remove_place", "Depot"), ("add", "a.7", "Copy", "Depot"),
                     ("add", "5", "Ship", "Main house", 18)):
            if call[0] == "move_place" and call[1] == "Depot":
                self.open().add_place("Main house / Room 3", 5)
                before = self.everything()
            self.refused(getattr(self.open(), call[0]), *call[1:])
            self.assertEqual(self.everything(), before, f"'After any of them the collection is as it was before.' {call}")

    def test_only_the_capitals_of_a_name_change(self):
        self.open().rename_place("Depot / Shelf 2", "SHELF 2", by="anna")
        self.assertEqual(self.place("a.7"), "Depot / SHELF 2")
        self.assertEqual(self.changes("A.7"), [("Depot / Shelf 2", "Depot / SHELF 2", "renamed")],
                         "'There is an entry for every object whose place, as it is shown, changes'")
        self.assertEqual(self.open().where("A.7", "2026-11-02"), "Depot / Shelf 2", "'as it was called then'")

    def test_name_of_a_removed_place_is_used_again(self):
        self.at("2026-11-04T12:00:00Z").move("A.7", "Main house")
        self.at("2026-11-05T12:00:00Z").remove_place("Depot / Shelf 2")
        self.open().add_place("Shelf 2")
        self.at("2026-11-06T12:00:00Z").rename_place("Shelf 2", "Rack")
        self.at("2026-11-07T12:00:00Z").move("A.7", "Rack")
        promise = "'`from` and `to` are what the places were called at that moment. Later changes don't touch them.'"
        self.assertEqual(self.changes("A.7"), [("Depot / Shelf 2", "Main house", "moved"), ("Main house", "Rack", "moved")], promise)
        self.assertEqual([self.open().where("A.7", f"2026-11-0{day}") for day in (3, 4, 6, 7)], ["Depot / Shelf 2", "Main house", "Main house", "Rack"], promise)

    def test_changes_of_a_place_before_and_after_the_object_came(self):
        self.at("2026-11-04T12:00:00Z").rename_place("Depot / Shelf 10", "Rack")
        self.at("2026-11-05T12:00:00Z").move("A.7", "Depot / Rack")
        self.at("2026-11-06T12:00:00Z").move_place("Depot / Rack", "Main house")
        self.at("2026-11-07T12:00:00Z").move("A.7", "Depot")
        self.at("2026-11-08T12:00:00Z").rename_place("Main house / Rack", "Stand")
        self.assertEqual([self.open().where("A.7", f"2026-11-0{day}") for day in range(4, 9)],
                         ["Depot / Shelf 2", "Depot / Rack", "Main house / Rack", "Depot", "Depot"],
                         "'gives the place at the end of that day (UTC), as it was called then'")
        self.assertEqual(self.run_program("website")[-1], "A.7,Bell rope,Depot", "'`place` is only the first level.'")

    def test_everything_is_in_the_new_file(self):
        self.open().get("A.7")
        backup = json.loads(self.path.read_text())
        self.open().lend("A.7", "School", "2027-02-01")
        self.open().move_place("Depot / Shelf 2", None)
        self.path.unlink()
        self.assertEqual(self.open().get("A.7")["loan"], {"to": "School", "until": "2027-02-01"}, "'Everything goes into an SQLite file next to the JSON file'")
        self.assertEqual(self.changes("A.7"), [("Depot / Shelf 2", "Shelf 2", "place moved")])
        self.assertEqual(backup, DATA, "'After that the JSON file is neither read nor changed again, we keep it as a backup.'")


if __name__ == "__main__":
    unittest.main()
