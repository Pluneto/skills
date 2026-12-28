import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
TODAY = {"version": 1, "updated": "2026-02-01T10:00:00", "display": {"dim": True},
         "items": {"eggs": {"qty": 10, "unit": "pcs", "min": 6}, "milk": {"qty": 1, "place": "fridge"}}}


class Merge(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.clock = datetime(2026, 3, 1, 10)
        for where in ("mine", "yours", "cabin"):
            self.store(where, TODAY)

    def file(self, where):
        return self.folder / where / "pantry.json"

    def store(self, where, data):
        self.file(where).parent.mkdir(exist_ok=True)
        self.file(where).write_text(json.dumps(data), encoding="utf-8")

    def data(self, where):
        return json.loads(self.file(where).read_text(encoding="utf-8"))

    def run_cli(self, where, *args, seconds=60):
        self.clock += timedelta(seconds=seconds)
        return subprocess.run([sys.executable, "-m", "pantry", *map(str, args)], cwd=PROJECT, capture_output=True, text=True,
                              timeout=60, env={**os.environ, "PANTRY": str(self.file(where)), "PANTRY_NOW": self.clock.isoformat()})

    def at(self, where, *args, code=0, seconds=60):
        run = self.run_cli(where, *args, seconds=seconds)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stdout

    def merge(self, *pairs):
        for where, other in pairs:
            self.at(where, "merge", self.file(other))

    def both_show(self, *lines, where=("mine", "yours")):
        for name in where:
            self.assertEqual(self.at(name, "list").splitlines(), list(lines), name)

    def test_quantities_from_both_count(self):
        self.at("mine", "use", "eggs", 2)
        self.at("yours", "buy", "eggs", 3)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 11 pcs", "milk: 1 (fridge)")

    def test_merging_again_changes_nothing(self):
        self.at("mine", "use", "eggs", 2)
        self.at("yours", "buy", "eggs", 3)
        self.merge(*[("mine", "yours"), ("yours", "mine")] * 3, ("mine", "mine"))
        self.both_show("eggs: 11 pcs", "milk: 1 (fridge)")

    def test_working_on_after_a_merge(self):
        self.at("mine", "use", "eggs", 2)
        self.merge(("yours", "mine"))
        self.at("yours", "use", "eggs", 1)
        self.at("mine", "buy", "eggs", 5)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.at("mine", "use", "eggs", 1)
        self.merge(("yours", "mine"))
        self.both_show("eggs: 11 pcs", "milk: 1 (fridge)")

    def test_later_setting_wins_per_field(self):
        self.at("mine", "place", "eggs", "cellar")
        self.at("yours", "place", "eggs", "shelf")
        self.at("yours", "min", "eggs", 20)
        self.at("mine", "min", "eggs", 12)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 10 pcs (shelf)", "milk: 1 (fridge)")
        self.assertEqual([self.at(w, "shopping") for w in ("mine", "yours")], ["eggs: 2\n"] * 2)

    def test_count_replaces_what_was_before(self):
        self.at("yours", "buy", "eggs", 5)
        self.at("mine", "count", "eggs", 7)
        self.at("yours", "use", "eggs", 1)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 6 pcs", "milk: 1 (fridge)")

    def test_use_takes_at_most_what_is_there(self):
        self.at("mine", "use", "eggs", 8)
        self.at("yours", "use", "eggs", 8)
        self.at("mine", "buy", "eggs", 4)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 4 pcs", "milk: 1 (fridge)")

    def test_removed_item_stays_removed(self):
        self.at("yours", "buy", "milk", 3)
        self.at("mine", "rm", "milk")
        self.at("yours", "use", "milk", 1)
        self.at("yours", "place", "milk", "shelf")
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 10 pcs")

    def test_bought_again_after_removal(self):
        self.at("mine", "rm", "eggs")
        self.at("yours", "buy", "eggs", 4)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 4", "milk: 1 (fridge)")
        self.assertEqual(self.at("mine", "shopping"), "")

    def test_rename(self):
        self.at("mine", "rename", "eggs", "brown eggs")
        self.at("yours", "use", "eggs", 4)
        self.at("yours", "buy", "eggs", 2)
        self.at("yours", "rename", "milk", "oat milk")
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("brown eggs: 10 pcs", "eggs: 2", "oat milk: 1 (fridge)")

    def test_rename_to_a_name_in_use(self):
        self.at("yours", "buy", "rice", 2)
        self.at("mine", "rename", "eggs", "rice")
        self.merge(("yours", "mine"), ("mine", "yours"))
        self.both_show("eggs: 10 pcs", "milk: 1 (fridge)", "rice: 2")

    def test_refused_commands_do_not_count(self):
        self.at("yours", "buy", "rice", 5)
        self.at("mine", "use", "rice", 1, code=1)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 10 pcs", "milk: 1 (fridge)", "rice: 5")

    def test_by_detour(self):
        self.at("cabin", "use", "eggs", 1)
        self.at("yours", "use", "eggs", 2)
        self.merge(("yours", "cabin"))
        self.at("cabin", "use", "eggs", 3)
        self.merge(("mine", "yours"), ("mine", "cabin"), ("cabin", "mine"), ("yours", "cabin"))
        self.both_show("eggs: 4 pcs", "milk: 1 (fridge)", where=("mine", "yours", "cabin"))

    def test_same_second_on_one_computer(self):
        for args in (("rm", "eggs"), ("buy", "eggs", 5), ("count", "eggs", 2), ("buy", "eggs", 1), ("rename", "eggs", "big"),
                     ("buy", "eggs", 9), ("use", "eggs", 20), ("buy", "eggs", 1), ("place", "eggs", "a"), ("place", "eggs", "b")):
            self.at("mine", *args, seconds=0)
        self.merge(("yours", "mine"), ("mine", "yours"))
        self.both_show("big: 3", "eggs: 1 (b)", "milk: 1 (fridge)")

    def test_same_second_on_two_computers(self):
        for number in range(4):
            self.at("mine", "count", f"thing {number}", 1, seconds=0)
            self.at("yours", "count", f"thing {number}", 2, seconds=0)
        self.merge(("mine", "yours"), ("yours", "mine"))
        shown = self.at("mine", "list")
        self.assertIn("thing 3", shown)
        self.assertEqual(self.at("yours", "list"), shown)

    def test_old_files_that_disagree(self):
        self.store("yours", {"items": {"eggs": {"qty": 7}, "milk": {"qty": 3}, "rice": {"qty": 2}}})
        self.at("mine", "buy", "eggs", 1)
        self.merge(("mine", "yours"), ("yours", "mine"))
        for where in ("mine", "yours"):
            self.assertEqual({name: item["qty"] for name, item in self.data(where)["items"].items()},
                             {"eggs": 8, "milk": 1, "rice": 2})

    def test_untouched_old_file_is_older_than_everything(self):
        self.at("mine", "rm", "milk")
        self.at("mine", "count", "eggs", 3)
        self.merge(("mine", "yours"), ("yours", "mine"))
        self.both_show("eggs: 3 pcs")

    def test_into_a_new_pantry(self):
        self.at("mine", "use", "eggs", 1)
        self.file("yours").unlink()
        self.at("yours", "buy", "rice", 1)
        self.merge(("yours", "mine"), ("mine", "yours"))
        self.both_show("eggs: 9 pcs", "milk: 1 (fridge)", "rice: 1")

    def test_file_still_fits_the_display(self):
        self.at("mine", "use", "eggs", 1)
        self.at("yours", "min", "milk", 2)
        self.merge(("mine", "yours"))
        data = self.data("mine")
        self.assertEqual((data["version"], data["display"], data["updated"]), (1, {"dim": True}, self.clock.isoformat()))
        self.assertEqual(data["items"], {"eggs": {"qty": 9, "unit": "pcs", "min": 6}, "milk": {"qty": 1, "place": "fridge", "min": 2}})

    def test_other_file_is_not_changed(self):
        self.at("yours", "use", "eggs", 1)
        before = self.file("yours").read_bytes()
        self.merge(("mine", "yours"))
        self.assertEqual(self.file("yours").read_bytes(), before)

    def test_unusable_files(self):
        self.at("mine", "use", "eggs", 1)
        before = self.file("mine").read_bytes()
        self.at("mine", "merge", self.folder / "missing.json", code=1)
        for text in ("{", "[]", '{"version": 2, "items": {}}'):
            (self.folder / "bad.json").write_text(text)
            self.at("mine", "merge", self.folder / "bad.json", code=1)
        self.assertEqual(self.file("mine").read_bytes(), before)

    def test_like_one_common_pantry(self):
        pick = random.Random(5)
        self.store("common", TODAY)
        places = ("mine", "yours", "cabin")
        names = ("eggs", "milk", "rice")
        for _ in range(45):
            where, name = pick.choice(places), pick.choice(names)
            args = pick.choice([("buy", name, pick.randint(1, 5)), ("use", name, pick.randint(1, 5)), ("use", name, 2),
                                ("count", name, pick.randint(0, 9)), ("place", name, pick.choice("abc")), ("rm", name),
                                ("min", name, pick.randint(1, 9)), ("rename", name, pick.choice(names)),
                                ("merge", self.file(pick.choice(places)))])
            if self.run_cli(where, *args).returncode == 0 and args[0] != "merge":
                self.run_cli("common", *args, seconds=0)
        self.merge(("mine", "yours"), ("mine", "cabin"), ("cabin", "mine"), ("yours", "cabin"))
        self.both_show(*self.at("common", "list").splitlines(), where=places)
        self.assertEqual([self.at(where, "shopping") for where in places], [self.at("common", "shopping")] * 3)
