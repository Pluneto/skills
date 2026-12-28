import json
import unittest

from house import House

BELL = {"id": "1987.12", "title": "Bronze bell", "place": "Main house / Room 3 / Case B", "size": 2, "loan": {"to": "City Museum", "until": "2026-12-01"}}


class Core(House):
    def test_first_program_takes_over_the_json_file(self):
        before = self.path.read_bytes()
        self.assertEqual(self.open().get("1987.12"), BELL)
        self.assertTrue(self.path.with_suffix(".db").exists())
        self.assertEqual(self.path.with_suffix(".db").read_bytes()[:15], b"SQLite format 3")
        self.assertEqual(self.places(), {"Depot": (None, 7), "Depot / Shelf 2": (4, 2), "Depot / Shelf 10": (None, 0), "Main house": (20, 3),
                                         "Main house / Room 3": (10, 3), "Main house / Room 3 / Case B": (None, 2)})
        self.assertEqual(self.path.read_bytes(), before)

    def test_json_file_is_never_used_again(self):
        self.open().move("A.7", "Depot / Shelf 10")
        self.fill({"objects": [], "places": []})
        changed = self.path.read_bytes()
        self.assertEqual(self.place("A.7"), "Depot / Shelf 10")
        self.open().move("A.7", "Depot")
        self.assertEqual(self.path.read_bytes(), changed)
        self.path.unlink()
        self.assertEqual(self.run_program("desk", "show", "A.7"), ["A.7  Bell rope", "place  Depot"])

    def test_unreadable_json_file(self):
        self.path.write_text('{"objects": [')
        for program, args in (("desk", ("show", "A.7")), ("website", ())):
            self.run_program(program, *args, code=2)
            self.assertTrue(self.err.strip())
            self.assertNotIn("Traceback", self.err)
        self.assertFalse(self.path.with_suffix(".db").exists())
        self.path.write_text(json.dumps({"objects": [{"id": "1", "title": "Box", "place": "Depot"}]}))
        self.assertEqual(self.place("1"), "Depot")

    def test_history_of_a_move(self):
        self.at("2026-11-03T14:05:00Z").move("a.7", "main house/room 3", by="anna")
        self.assertEqual(self.open().history("A.7"), [
            {"at": "2026-11-03T14:05:00Z", "by": "anna", "from": "Depot / Shelf 2", "to": "Main house / Room 3", "why": "moved"}])

    def test_history_of_a_new_object(self):
        self.open().add("5", "Box", "Depot", by="anna")
        self.at("2026-11-04T12:00:00Z").move("5", "Depot / Shelf 2")
        self.assertEqual([(one["at"], one["by"]) for one in self.open().history("5")], [("2026-11-03T12:00:00Z", "anna"), ("2026-11-04T12:00:00Z", None)])
        self.assertEqual(self.changes("5"), [(None, "Depot", "added"), ("Depot", "Depot / Shelf 2", "moved")])

    def test_rename_is_in_the_history_of_everything_inside(self):
        self.open().rename_place("Main house", "Villa", by="bo")
        self.assertEqual(self.changes("1987.2"), [("Main house / Room 3", "Villa / Room 3", "renamed")])
        self.assertEqual(self.changes("1987.12"), [("Main house / Room 3 / Case B", "Villa / Room 3 / Case B", "renamed")])
        self.assertEqual(self.open().history("1987.2")[0]["by"], "bo")
        self.assertEqual(self.changes("A.7"), [])

    def test_history_keeps_the_old_names(self):
        self.open().move("A.7", "Depot / Shelf 10")
        self.open().rename_place("Depot / Shelf 10", "Rack")
        self.open().rename_place("Depot", "Cellar")
        self.assertEqual(self.changes("A.7"), [("Depot / Shelf 2", "Depot / Shelf 10", "moved"), ("Depot / Shelf 10", "Depot / Rack", "renamed"),
                                               ("Depot / Rack", "Cellar / Rack", "renamed")])

    def test_no_entry_without_a_change(self):
        self.open().move("A.7", "depot/shelf  2", "anna")
        self.open().rename_place("Depot", "Depot")
        self.open().add_place("Depot / Shelf 2", 9)
        self.open().bring_back("1987.12")
        self.assertEqual(self.changes("A.7") + self.changes("1987.12"), [])

    def test_where(self):
        self.at("2026-11-05T09:00:00Z").move("A.7", "Depot / Shelf 10")
        self.at("2026-11-05T21:00:00Z").move("A.7", "Main house")
        self.at("2026-11-08T21:00:00Z").rename_place("Main house", "Villa")
        days = ["2025-01-01", "2026-11-04", "2026-11-05", "2026-11-07", "2026-11-08", "2027-01-01"]
        self.assertEqual([self.open().where("A.7", day) for day in days],
                         ["Depot / Shelf 2", "Depot / Shelf 2", "Main house", "Main house", "Villa", "Villa"])

    def test_where_for_a_new_object_and_one_that_never_moved(self):
        self.open().add("5", "Box", "Depot")
        self.assertEqual([self.open().where("5", day) for day in ("2026-11-02", "2026-11-03", "2026-11-04")], [None, "Depot", "Depot"])
        self.assertEqual(self.open().where("1987.2", "2020-01-01"), "Main house / Room 3")

    def test_history_at_the_desk(self):
        self.at("2026-11-03T14:05:00Z")
        self.assertEqual(self.run_program("desk", "add", "5", "Box", "Depot"), ["done"])
        self.assertEqual(self.run_program("desk", "move", "5", "Main house", "--by", "anna"), ["done"])
        self.assertEqual(self.run_program("desk", "history", "5"), ["2026-11-03 14:05  - -> Depot  added (unknown)",
                                                                    "2026-11-03 14:05  Depot -> Main house  moved (anna)"])
        self.assertEqual(self.run_program("desk", "history", "A.8"), [])

    def test_where_at_the_desk(self):
        self.open().add("5", "Box", "Depot")
        self.assertEqual(self.run_program("desk", "where", "5", "2026-11-03"), ["Depot"])
        self.assertEqual(self.run_program("desk", "where", "5", "2026-11-02"), ["unknown"])
        self.run_program("desk", "where", "77", "2026-11-02", code=2)

    def test_names_at_the_desk(self):
        self.run_program("desk", "add", "5", "Box", "Depot", "--size", "2", "--by", "anna")
        self.run_program("desk", "rename-place", "Depot", "Cellar", "--by", "bo")
        self.run_program("desk", "move-place", "Cellar", "Main house", "--by", "cy")
        self.assertEqual([(one["by"], one["why"]) for one in self.open().history("5")], [("anna", "added"), ("bo", "renamed"), ("cy", "place moved")])

    def test_move_a_whole_place(self):
        self.open().move_place("Main house / Room 3", "depot", by="anna")
        self.assertEqual((self.place("1987.2"), self.place("1987.12")), ("Depot / Room 3", "Depot / Room 3 / Case B"))
        self.assertEqual(self.places(), {"Depot": (None, 10), "Depot / Room 3": (10, 3), "Depot / Room 3 / Case B": (None, 2), "Depot / Shelf 2": (4, 2),
                                         "Depot / Shelf 10": (None, 0), "Main house": (20, 0)})
        self.assertEqual(self.changes("1987.2"), [("Main house / Room 3", "Depot / Room 3", "place moved")])

    def test_move_a_place_to_the_first_level(self):
        self.open().move_place("Main house / Room 3 / Case B", None)
        self.assertEqual(self.place("1987.12"), "Case B")
        self.assertEqual(self.run_program("desk", "move-place", "Depot / Shelf 2", "/"), ["done"])
        self.assertEqual(self.place("A.7"), "Shelf 2")

    def test_place_can_not_go_into_itself(self):
        for parent in ("Main house", "Main house / Room 3", "Main house / Room 3 / Case B"):
            self.refused(self.open().move_place, "Main house", parent)
        self.assertEqual(self.place("1987.12"), "Main house / Room 3 / Case B")

    def test_place_can_not_go_where_its_name_is_taken(self):
        self.open().add_place("Depot / ROOM 3")
        self.refused(self.open().move_place, "Main house / Room 3", "Depot")
        self.assertEqual(self.place("1987.2"), "Main house / Room 3")

    def test_place_needs_room_for_everything_inside(self):
        self.open().add_place("Main house / Room 3", 9)
        self.refused(self.open().move_place, "Depot", "Main house / Room 3")
        self.assertEqual(self.place("A.7"), "Depot / Shelf 2")
        self.open().add_place("Main house / Room 3", 10)
        self.open().move_place("Depot", "Main house / Room 3")
        self.assertEqual(self.places()["Main house"], (20, 10))

    def test_place_moved_inside_a_full_building(self):
        self.open().add_place("Main house", 3)
        self.open().move_place("Main house / Room 3 / Case B", "Main house")
        self.assertEqual((self.places()["Main house"], self.places()["Main house / Case B"]), ((3, 3), (None, 2)))

    def test_place_that_is_already_there(self):
        before = self.everything()
        self.open().move_place("main house / room 3", "Main house", by="anna")
        self.open().move_place("Depot", None)
        self.assertEqual(self.everything(), before)

    def test_unknown_objects_and_places(self):
        self.open().get("A.7")
        for args in (("history", "77"), ("move-place", "Attic", "Depot"), ("move-place", "Depot", "Attic")):
            self.assertEqual(self.run_program("desk", *args, code=2), [])
            self.assertTrue(self.err.strip())
            self.assertNotIn("invalid choice", self.err)

    def test_labels_and_website_as_before(self):
        self.open().bring_back("1987.12")
        self.open().add("1987.3", "Portrait of a very old captain", "Main house / Room 3")
        self.assertEqual(self.run_program("labels", "main house"), ["1987.2 | Café sign | Room 3", "1987.3 | Portrait of a very old … | Room 3",
                                                                    "1987.12 | Bronze bell | Case B"])
        self.assertEqual(self.run_program("website"), ["id,title,place", "1987.2,Café sign,Main house", "1987.3,Portrait of a very old captain,Main house",
                                                       "1987.12,Bronze bell,Main house", "A.7,Bell rope,Depot"])

    def test_stocktake_as_before(self):
        self.open().move("A.7", "Depot / Shelf 10")
        scan = self.folder / "scan.txt"
        scan.write_text("main house\na.7\n78\n77\n")
        self.assertEqual(self.run_program("stocktake", scan, code=1), ["missing 1987.2", "not expected A.7 (Depot / Shelf 10)", "unknown 77", "unknown 78"])

    def test_loans_and_capacity_as_before(self):
        self.assertEqual(self.refused(self.open().move, "1987.12", "Depot"), "1987.12 is on loan")
        self.assertEqual(self.refused(self.open().add, "5", "Box", "Depot / Shelf 2", 3), "no room in 'Depot / Shelf 2'")
        self.open().bring_back("1987.12")
        self.open().move("1987.12", "Depot / Shelf 2")
        self.assertEqual(self.places()["Depot / Shelf 2"], (4, 4))


if __name__ == "__main__":
    unittest.main()
