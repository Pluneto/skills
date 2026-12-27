import copy
import sys
import unittest
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from pick import Conflict, DictIndex, PickError, Spec, Version, resolve


def needs(names, **more):
    return {"requires": names, **more}


class Plain:
    def __init__(self, data):
        self.data, self.calls = data, Counter()

    def versions(self, name):
        self.calls["versions", name] += 1
        return list(self.data.get(name, {}))

    def requires(self, name, version):
        self.calls["requires", name, version] += 1
        return dict(self.data[name][version].get("requires", {}))


class Full(Plain):
    def withdrawn(self, name):
        self.calls["withdrawn", name] += 1
        return [v for v, facts in self.data.get(name, {}).items() if facts.get("withdrawn")]

    def extras(self, name, version):
        self.calls["extras", name, version] += 1
        return copy.deepcopy(self.data[name][version].get("extras", {}))


class Case(unittest.TestCase):
    def pick(self, data, wanted, **more):
        return resolve(DictIndex(data), wanted, **more)

    def conflict(self, data, wanted, **more):
        with self.assertRaises(Conflict) as caught:
            self.pick(data, wanted, **more)
        return caught.exception


class TestVersions(Case):
    CORE = {"core": {"1.0.0": {}, "2.0.0-beta.2": {}, "2.0.0-beta.10": {}, "2.0.0-alpha": {}}}

    def test_order(self):
        texts = ["1.0.0-1", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1",
                 "1.0.0", "1.0.1-a", "1.0.1"]
        self.assertEqual(sorted(reversed(texts), key=Version.parse), texts)
        self.assertEqual(Version.parse("1.2-rc.1"), Version.parse("1.2.0-rc.1"))

    def test_not_chosen_unless_asked(self):
        self.assertEqual(self.pick(self.CORE, {"core": ">=1"}), {"core": "1.0.0"})
        self.assertEqual(self.conflict(self.CORE, {"core": ">1"}).package, "core")

    def test_chosen_when_a_spec_names_one_or_in_pre(self):
        self.assertEqual(self.pick(self.CORE, {"core": ">=2.0.0-beta.1"}), {"core": "2.0.0-beta.10"})
        self.assertEqual(self.pick(self.CORE, {"core": "*"}, pre=["core"]), {"core": "2.0.0-beta.10"})
        self.assertEqual(self.pick(self.CORE, {"core": "*"}, pre=["maps"]), {"core": "1.0.0"})

    def test_upper_ends_rule_out_test_versions(self):
        self.assertEqual(self.pick(self.CORE, {"core": "<2"}, pre={"core"}), {"core": "1.0.0"})
        self.assertFalse(Spec.parse("~1.4").allows(Version.parse("2.0.0-beta.1")))
        self.assertFalse(Spec.parse("~1.4.2").allows(Version.parse("1.5.0-rc.1")))
        self.assertEqual(self.pick(self.CORE, {"core": "<2.0.0-beta.9"}), {"core": "2.0.0-beta.2"})

    def test_asked_for_by_a_package_chosen_later(self):
        data = {**self.CORE, "maps": {"1": needs({"core": ">=2.0.0-beta.1"})}}
        self.assertEqual(self.pick(data, {"core": "*", "maps": "*"}), {"core": "2.0.0-beta.10", "maps": "1"})

    def test_newest_release_wins_over_an_older_test_version(self):
        data = {"core": {"2.0.0-rc.1": {}, "2.0.0": {}, "1.0.0": {}}}
        self.assertEqual(self.pick(data, {"core": ">=1.0.0-rc.1"}, pre=("core",)), {"core": "2.0.0"})


class Withdrawn(Case):
    DATA = {"core": {"1.0": {}, "1.1": {"withdrawn": True}}}

    def test_not_chosen(self):
        self.assertEqual(self.pick(self.DATA, {"core": "*"}), {"core": "1.0"})
        self.assertEqual(self.conflict(self.DATA, {"core": ">=1.1"}).package, "core")

    def test_chosen_when_asked_for_exactly(self):
        self.assertEqual(self.pick(self.DATA, {"core": "==1.1.0"}), {"core": "1.1"})
        data = {**self.DATA, "maps": {"1": needs({"core": "==1.1"})}}
        self.assertEqual(self.pick(data, {"core": "*", "maps": "*"}), {"core": "1.1", "maps": "1"})


class Locked(Case):
    DATA = {"a": {"1": {}, "2": {}, "3": {}}, "b": {"1": {"withdrawn": True}, "2": {}, "3-rc.1": {}}}

    def test_stays_also_test_and_withdrawn(self):
        self.assertEqual(self.pick(self.DATA, {"a": "*", "b": "*"}, locked={"a": "2", "b": "1"}), {"a": "2", "b": "1"})
        self.assertEqual(self.pick(self.DATA, {"a": "<3", "b": "*"}, locked={"a": "1.0.0", "b": "3-rc.1"}), {"a": "1", "b": "3-rc.1"})

    def test_newest_when_it_does_not_fit_or_is_gone(self):
        self.assertEqual(self.pick(self.DATA, {"a": ">1", "b": "*"}, locked={"a": "1", "b": "1.5", "gone": "4"}), {"a": "3", "b": "2"})

    def test_update_chooses_afresh(self):
        locked = {"a": "1", "b": "1"}
        self.assertEqual(self.pick(self.DATA, {"a": "*", "b": "*"}, locked=locked, update=["b"]), {"a": "1", "b": "2"})
        self.assertEqual(locked, {"a": "1", "b": "1"})

    def test_gives_way_when_there_is_no_other_answer(self):
        data = {"a": {"1": needs({"z": "<2"}), "2": needs({"z": ">=2"})}, "y": {"1": needs({"z": ">=2"})}, "z": {"1": {}, "2": {}}}
        self.assertEqual(self.pick(data, {"a": "*", "y": "*"}, locked={"a": "1", "z": "1"}), {"a": "2", "y": "1", "z": "2"})


class Extras(Case):
    DATA = {"maps": {"2": {}, "1": {"extras": {"web": {"http": "*"}, "sql": {"db": ">=1"}, "all": {"maps[web,sql]": "*"}}}},
            "http": {"1": {}, "2": {}}, "db": {"1": {}}, "zoo": {"1": needs({"maps[web]": "*", "http": "<2"})}}

    def test_extras_add_what_they_need(self):
        self.assertEqual(self.pick(self.DATA, {"maps[web]": ">=1"}), {"http": "2", "maps": "1"})
        self.assertEqual(self.pick(self.DATA, {"maps[web,sql]": "*"}), {"db": "1", "http": "2", "maps": "1"})
        self.assertEqual(self.pick(self.DATA, {"maps": "*"}), {"maps": "2"})

    def test_plain_and_extra_name_together(self):
        self.assertEqual(self.pick(self.DATA, {"maps": "*", "maps[sql]": "*"}), {"db": "1", "maps": "1"})
        self.assertEqual(self.conflict(self.DATA, {"maps": ">1", "maps[sql]": "*"}).package, "maps")

    def test_asked_for_by_a_package_chosen_later(self):
        self.assertEqual(self.pick(self.DATA, {"maps": "*", "zoo": "*"}), {"http": "1", "maps": "1", "zoo": "1"})
        self.assertEqual(self.pick(self.DATA, {"maps": "<2", "zoo": "*"}), {"http": "1", "maps": "1", "zoo": "1"})

    def test_extra_that_needs_extras_of_its_own_package(self):
        self.assertEqual(self.pick(self.DATA, {"maps[all]": "*"}), {"db": "1", "http": "2", "maps": "1"})

    def test_unknown_extra(self):
        self.assertEqual(self.conflict(self.DATA, {"maps[nothing]": "*"}).package, "maps")


class Reasons(Case):
    def test_everybody_is_named(self):
        data = {"app": {"1.0": needs({"core": "<3"})}, "maps": {"1.4.0": needs({"core": ">=2"})}, "core": {"1.0": {}, "2.0": {}}}
        error = self.conflict(data, {"core": "<2", "app": "*", "maps": "*"})
        self.assertEqual(error.package, "core")
        self.assertEqual(sorted(error.reasons), [("app 1.0", "<3"), ("maps 1.4.0", ">=2"), ("you", "<2")])
        self.assertTrue(str(error).startswith("no version of core fits: "), error)
        for words in ("you want <2", "app 1.0 wants <3", "maps 1.4.0 wants >=2"):
            self.assertIn(words, str(error))

    def test_needs_of_an_extra_come_from_its_package(self):
        data = {"maps": {"1.0": {"extras": {"web": {"http": ">=9"}}}}, "http": {"1": {}}}
        self.assertEqual(self.conflict(data, {"maps[web]": "*"}).reasons, [("maps 1.0", ">=9")])


class Indexes(Case):
    def test_index_with_only_the_two_old_methods(self):
        data = {"maps": {"1.0": needs({"core": "*"})}, "core": {"1.0": {"withdrawn": True}, "2.0-rc.1": {}}}
        self.assertEqual(resolve(Plain(data), {"maps": "*"}), {"core": "1.0", "maps": "1.0"})
        self.assertRaises(Conflict, resolve, Plain(data), {"maps[web]": "*"})

    def test_never_asks_twice_or_about_other_packages(self):
        data = {"a": {"2": needs({"c": "<2"}), "1": needs({"d[x]": "*"})}, "b": {"1": needs({"c[y]": ">=2"})},
                "c": {"1": {}, "2": {"extras": {"y": {"d": "*"}}}}, "d": {"1": {"extras": {"x": {}}}, "2": {"withdrawn": True}}, "other": {"1": {}}}
        index = Full(data)
        self.assertEqual(resolve(index, {"a": "*", "b": "*"}), {"a": "1", "b": "1", "c": "2", "d": "1"})
        self.assertEqual({call: n for call, n in index.calls.items() if n > 1}, {})
        self.assertFalse([call for call in index.calls if "other" in call])

    def test_nothing_given_is_changed_and_answer_is_sorted(self):
        data = {"b": {"1": needs({"a[x]": "*"})}, "a": {"1": {"extras": {"x": {"c": "*"}}}}, "c": {"1": {}}}
        wanted, before = {"b": "*", "a": "*"}, copy.deepcopy(data)
        answer = self.pick(data, wanted, locked={"c": "1"}, update=["c"], pre=["a"])
        self.assertEqual(list(answer), ["a", "b", "c"])
        self.assertEqual((data, wanted), (before, {"b": "*", "a": "*"}))

    def test_unreadable_things(self):
        for wanted in ({"core": ">=1.0-"}, {"core": ">=1.0-a..b"}, {"maps[web": "*"}):
            with self.assertRaises(PickError, msg=wanted):
                self.pick({"core": {"1": {}}, "maps": {"1": {}}}, wanted)
