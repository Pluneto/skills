import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from pick import Conflict, DictIndex, PickError, Spec, Version, resolve

PROJECT = Path(__file__).resolve().parent.parent
DATA = {
    "maps": {"1.4.0": {"requires": {"core": ">=1.1"}}, "1.3.0": {}},
    "core": {"1.0.0": {}, "1.10.0": {}, "1.9": {}, "2.0.0": {}},
}


def needs(**names):
    return {"requires": names}


class Counting:
    def __init__(self, data):
        self.inner, self.calls = DictIndex(data), Counter()

    def versions(self, name):
        self.calls[name] += 1
        return self.inner.versions(name)

    def requires(self, name, version):
        self.calls[name, version] += 1
        return self.inner.requires(name, version)


class Versions(unittest.TestCase):
    def test_order(self):
        self.assertLess(Version.parse("1.9"), Version.parse("1.10.0"))
        self.assertEqual(Version.parse("1.2"), Version.parse("1.2.0"))

    def test_specs(self):
        for spec, yes, no in ((">=1.2,<2", "1.2", "2"), ("~1.2.3", "1.2.9", "1.3"), ("~1.2", "1.9", "2.0"), ("!=1.2", "1.3", "1.2.0"), ("==1", "1.0.0", "1.0.1")):
            self.assertTrue(Spec.parse(spec).allows(Version.parse(yes)), spec)
            self.assertFalse(Spec.parse(spec).allows(Version.parse(no)), spec)

    def test_mistakes(self):
        for text in ("", "1.2", ">=x", ">=1,", ">=1.2.3.4"):
            self.assertRaises(PickError, Spec.parse, text)


class Resolving(unittest.TestCase):
    def test_newest_that_works(self):
        self.assertEqual(resolve(DictIndex(DATA), {"maps": "*", "core": "<2"}), {"core": "1.10.0", "maps": "1.4.0"})
        self.assertEqual(resolve(DictIndex(DATA), {"maps": "*", "core": "<1.1"}), {"core": "1.0.0", "maps": "1.3.0"})

    def test_goes_back(self):
        data = {"a": {"2": needs(c="<2"), "1": {}}, "b": {"1": needs(c=">=2")}, "c": {"1": {}, "2": {}}}
        self.assertEqual(resolve(DictIndex(data), {"a": "*", "b": "*"}), {"a": "1", "b": "1", "c": "2"})

    def test_circle(self):
        data = {"a": {"1": needs(b="*")}, "b": {"1": needs(a=">=1")}}
        self.assertEqual(resolve(DictIndex(data), {"a": "*"}), {"a": "1", "b": "1"})

    def test_conflict(self):
        for wanted, package in (({"maps": "==1.4", "core": "<1.1"}, "core"), ({"nothing": "*"}, "nothing")):
            with self.assertRaises(Conflict) as caught:
                resolve(DictIndex(DATA), wanted)
            self.assertEqual(caught.exception.package, package)

    def test_asks_once(self):
        index = Counting({"a": {"2": needs(c="<2"), "1": needs(d="*")}, "b": {"1": needs(c=">=2")}, "c": {"1": {}, "2": {}}, "d": {"1": {}}, "e": {"1": {}}})
        resolve(index, {"a": "*", "b": "*"})
        self.assertEqual(set(index.calls.values()), {1})
        self.assertNotIn("e", index.calls)


class Command(unittest.TestCase):
    def test_prints(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, data in (("index", DATA), ("wanted", {"maps": "*"})):
                (Path(folder) / f"{name}.json").write_text(json.dumps(data))
            run = subprocess.run([sys.executable, "-m", "pick", f"{folder}/index.json", f"{folder}/wanted.json"], capture_output=True, text=True, cwd=PROJECT)
        self.assertEqual(run.stdout, "core 2.0.0\nmaps 1.4.0\n")
