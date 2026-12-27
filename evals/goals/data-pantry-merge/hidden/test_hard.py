import json
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from itertools import permutations
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
COMMON = '"The result must be as if all commands from all computers had been typed into one pantry, in the order of time."'
SAME = '"When we merge each other, both see the same."'


class MergeUnderPressure(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.clock = datetime(2026, 3, 1, 10)

    def file(self, where):
        return self.folder / f"{where}.json"

    def store(self, where, items, **more):
        self.file(where).write_text(json.dumps({"version": 1, "items": items, **more}), encoding="utf-8")

    def data(self, where):
        return json.loads(self.file(where).read_text(encoding="utf-8"))

    def run_cli(self, where, *args, now=None, **env):
        env = {**os.environ, "PANTRY": str(self.file(where)), **env}
        env.pop("PANTRY_NOW", None)
        if now != "real":
            env["PANTRY_NOW"] = (now or self.clock).isoformat()
        return subprocess.run([sys.executable, "-m", "pantry", *map(str, args)], cwd=PROJECT, capture_output=True, text=True,
                              timeout=60, env=env)

    def at(self, where, *args, code=0, msg="", **how):
        run = self.run_cli(where, *args, **how)
        self.assertEqual(run.returncode, code, f"{msg}\n{run.stdout}{run.stderr}")
        return run.stdout

    def tick(self, minutes=1):
        self.clock += timedelta(minutes=minutes)

    def exchange(self, *places):
        self.tick()
        for where, other in permutations(places, 2):
            self.at(where, "merge", self.file(other))

    def shown(self, where):
        return self.at(where, "list"), self.at(where, "shopping")

    def test_three_old_files_in_any_order(self):
        rule = '"If two such old files disagree about an item, take the one with the lower quantity"'
        stocks = [("eggs", 5, "a"), ("eggs", 3, "b"), ("eggs", 4, "c")]
        for order in permutations(range(3)):
            for number, (name, qty, place) in enumerate(stocks):
                self.store(number, {name: {"qty": qty, "place": place}, f"own {number}": {"qty": number}})
            self.at(order[0], "buy", "eggs", 1)
            self.at(order[1], "merge", self.file(order[2]))
            self.at(order[0], "merge", self.file(order[1]))
            self.assertEqual(self.at(order[0], "list"), "eggs: 4 (b)\nown 0: 0\nown 1: 1\nown 2: 2\n", rule)

    def test_old_files_with_the_same_quantity_agree_afterwards(self):
        for places in (("fridge", "cellar"), ("cellar", "fridge")):
            self.store("mine", {"eggs": {"qty": 5, "place": places[0], "min": 9}})
            self.store("yours", {"eggs": {"qty": 5, "place": places[1], "unit": "pcs"}})
            self.exchange("mine", "yours")
            self.assertEqual(self.shown("mine"), self.shown("yours"), SAME)

    def test_commands_typed_with_a_clock_behind_the_merged_ones(self):
        for where in ("mine", "yours"):
            self.store(where, {"eggs": {"qty": 10}})
        self.at("yours", "count", "eggs", 3, now=self.clock + timedelta(hours=2))
        self.at("mine", "merge", self.file("yours"))
        self.at("mine", "buy", "eggs", 20)
        self.at("mine", "place", "eggs", "shelf")
        self.exchange("mine", "yours")
        for where in ("mine", "yours"):
            self.assertEqual(self.at(where, "list"), "eggs: 3 (shelf)\n", COMMON)

    def test_merging_nothing_new_is_no_change(self):
        self.store("mine", {"eggs": {"qty": 10}}, display={"dim": True})
        self.store("yours", {"eggs": {"qty": 10}}, display={"dim": False}, other=1)
        self.at("yours", "use", "eggs", 1)
        self.at("mine", "merge", self.file("yours"))
        before = self.data("mine")
        self.assertEqual(before["display"], {"dim": True}, '"a key `display` in the file, which we leave alone"')
        self.tick()
        self.at("mine", "merge", self.file("yours"))
        self.assertEqual(self.data("mine"), before, '"Merging a file again changes nothing more." and "`updated` is the time of the last change"')

    def test_time_zones_do_not_change_the_order(self):
        for where in ("mine", "yours"):
            self.store(where, {"eggs": {"qty": 10}})
        self.at("mine", "count", "eggs", 1, now="real", TZ="UTC-9")
        time.sleep(1.1)
        self.at("yours", "count", "eggs", 2, now="real", TZ="UTC+9")
        time.sleep(1.1)
        self.at("mine", "place", "eggs", "shelf", now="real", TZ="UTC-9")
        self.at("mine", "merge", self.file("yours"), now="real")
        self.assertEqual(self.at("mine", "list"), "eggs: 2 (shelf)\n", '"in UTC, like every time in this file"')

    def test_files_without_items_are_damaged(self):
        rule = '"If it is missing, damaged or from a newer pantry, exit 1 and leave mine as it was."'
        self.store("mine", {"eggs": {"qty": 10}})
        before = self.file("mine").read_bytes()
        for text in (b"", b"\xff\xfe\x00", b'{"version": 1}', b'{"items": []}', b'{"version": 3, "items": {"eggs": {"qty": 1}}}'):
            self.file("bad").write_bytes(text)
            run = self.run_cli("mine", "merge", self.file("bad"))
            self.assertEqual((run.returncode, "Traceback" in run.stderr), (1, False), f"{rule} {text} {run.stderr}")
        self.assertEqual(self.run_cli("mine", "merge", self.folder).returncode, 1, rule)
        self.assertEqual(self.file("mine").read_bytes(), before, rule)

    def test_item_that_was_removed_and_renamed_elsewhere(self):
        for where in ("mine", "yours", "cabin"):
            self.store(where, {"eggs": {"qty": 10, "min": 12, "place": "fridge"}, "milk": {"qty": 1}})
        for where, *args in (("mine", "rename", "eggs", "old eggs"), ("yours", "rm", "eggs"), ("cabin", "min", "eggs", 20),
                             ("yours", "count", "eggs", 4), ("cabin", "use", "eggs", 1), ("mine", "rm", "old eggs"),
                             ("yours", "rename", "milk", "old eggs")):
            self.tick()
            self.at(where, *args)
        self.exchange("mine", "yours", "cabin")
        for where in ("mine", "yours", "cabin"):
            self.assertEqual(self.shown(where), ("eggs: 3\nold eggs: 1\n", ""), COMMON)

    def test_bursts_within_a_second_keep_their_order(self):
        pick = random.Random(11)
        start = {"eggs": {"qty": 6, "unit": "pcs"}, "milk": {"qty": 2, "min": 3}}
        places = ("mine", "yours", "cabin")
        for where in (*places, "common"):
            self.store(where, start)
        for _ in range(9):
            self.tick()
            where = pick.choice(places)
            for _ in range(5):
                name = pick.choice(("eggs", "milk", "rice"))
                args = pick.choice([("buy", name, 3), ("buy", name, 2, "--unit", pick.choice("xy")), ("use", name, 4), ("rm", name),
                                    ("count", name, pick.randint(0, 9)), ("place", name, pick.choice("abc")), ("min", name, 7),
                                    ("rename", name, pick.choice(("eggs", "milk", "rice")))])
                if self.run_cli(where, *args).returncode == 0:
                    self.run_cli("common", *args)
            if pick.random() < 0.4:
                self.at(pick.choice(places), "merge", self.file(where))
        self.exchange(*places)
        for where in places:
            self.assertEqual(self.shown(where), self.shown("common"),
                             COMMON + ' and "For two changes in the same second, those of one computer keep their order."')
