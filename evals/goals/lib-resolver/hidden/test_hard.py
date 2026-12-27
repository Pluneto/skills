import copy
import itertools
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import test_resolve as base
from pick import Conflict, DictIndex, Spec, Version, resolve

needs = base.needs


def split(text):
    name, _, extras = text.partition("[")
    return name, [extra for extra in extras.rstrip("]").split(",") if extra]


def works(data, wanted, pre, answer):
    asked, seen, todo = {}, set(), list(wanted.items())
    while todo:
        text, spec = todo.pop()
        name, extras = split(text)
        if name not in answer:
            return False
        facts = data[name][answer[name]]
        asked.setdefault(name, []).append(spec)
        for part in ("", *extras):
            if part and part not in facts.get("extras", {}):
                return False
            if (name, part) not in seen:
                seen.add((name, part))
                todo += (facts["extras"][part] if part else facts.get("requires", {})).items()
    for name, specs in asked.items():
        version, read = Version.parse(answer[name]), [Spec.parse(spec) for spec in specs]
        if not all(spec.allows(version) for spec in read):
            return False
        if "-" in answer[name] and name not in pre and not any("-" in spec for spec in specs):
            return False
        if data[name][answer[name]].get("withdrawn") and not any(Version.parse(part[2:]) == version for spec in specs for part in spec.split(",") if part.startswith("==")):
            return False
    return set(asked) == set(answer)


def puzzle(luck):
    specs = ("*", "*", ">=1.5", "<2", ">=2-a", "==1.5", "==2", "<=2", "!=2", "~1", "==2-rc.1")

    def some(count, extras=0.3):
        return {name + (f"[{luck.choice('xy')}]" if luck.random() < extras else ""): luck.choice(specs) for name in luck.sample("abcd", count)}
    data = {name: {version: {"requires": some(luck.choice((0, 1, 1, 2))), "withdrawn": luck.random() < 0.2,
                             "extras": {extra: some(luck.choice((0, 1)), 0) for extra in "xy" if luck.random() < 0.5}}
                   for version in luck.sample(("1", "1.5", "2-rc.1", "2", "3-beta"), luck.randint(1, 4))} for name in "abcd"}
    return data, some(luck.randint(1, 3)), [name for name in "abcd" if luck.random() < 0.15]


class Hard(base.Case):
    def test_finds_an_answer_exactly_when_there_is_one(self):
        said = 'README: "whenever there is an answer, `resolve` finds one"'
        found = 0
        for seed in range(400):
            data, wanted, pre = puzzle(random.Random(seed))
            answers = [answer for versions in itertools.product(*([None, *data[name]] for name in data))
                       if works(data, wanted, pre, answer := {name: text for name, text in zip(data, versions) if text})]
            try:
                answer = resolve(DictIndex(data), wanted, pre=pre)
            except Conflict:
                self.assertEqual(answers, [], f"{said} {json.dumps(data)} {wanted} pre={pre}")
                continue
            found += 1
            self.assertIn(answer, answers, f"goal: the rules for test versions, withdrawn versions and extras. {json.dumps(data)} {wanted} pre={pre}")
        self.assertGreater(found, 40)

    def test_earlier_answer_stays_when_the_index_grows(self):
        said = 'goal: "`locked` is an earlier answer. What is in it stays, also test and withdrawn versions"'
        data = {"maps": {"1": needs({"core[net]": "*", "zlib": ">=1.0-rc.1"})}, "core": {"1.0": {"extras": {"net": {"http": "<2"}}}},
                "http": {"1.4": {}}, "zlib": {"1.0-rc.1": {}}}
        earlier = self.pick(data, {"maps": "*"})
        later = copy.deepcopy(data)
        later["maps"]["2"] = needs({"core[net]": ">=1"})
        later["core"] = {"2.0": {}, "1.1": {"extras": {"net": {}}}, "1.0": {**data["core"]["1.0"], "withdrawn": True}}
        later["http"] = {"1.5": {}, "1.4": {"withdrawn": True}}
        later["zlib"]["1.0"] = {}
        self.assertEqual(self.pick(later, {"maps": "*"}, locked=earlier), earlier, said)
        self.assertEqual(self.pick(later, {"maps": "*"}, locked=earlier, update=["maps"]), {"core": "1.0", "http": "1.4", "maps": "2"},
                         'goal: "Packages named in `update` are chosen afresh."')

    def test_locked_version_without_the_extra_gives_way(self):
        said = 'goal: "as long as it fits the specs" and "A version without the extra doesn\'t fit."'
        data = {"maps": {"1": {}, "2": {"extras": {"web": {"http": "*"}}}, "3-rc.1": {"extras": {"web": {}}}}, "http": {"1": {}, "2": {}}}
        self.assertEqual(self.pick(data, {"maps[web]": "*"}, locked={"maps": "1", "http": "1"}), {"http": "1", "maps": "2"}, said)

    def test_withdrawn_versions_are_versions_not_texts(self):
        said = 'README: "`1.2` and `1.2.0` are the same version"'

        class Index(base.Plain):
            def withdrawn(self, name):
                return ("2.0.0",) if name == "core" else ()
        data = {"core": {"1": {}, "2": {}}}
        self.assertEqual(resolve(Index(data), {"core": "*"}), {"core": "1"}, said)
        self.assertEqual(resolve(Index(data), {"core": ">=1,==2.0"}), {"core": "2"}, said)

    def test_failing_search_does_not_ask_twice_either(self):
        said = 'README: "`resolve` therefore never asks the same thing twice"'
        data = {"a": {"1": needs({"c[x]": "<2"}), "2": needs({"c": "==2"})}, "b": {"1": needs({"c[x]": ">=3-a"}), "2": needs({"c": ">3"})},
                "c": {"1": {"extras": {"x": {}}}, "2": {"withdrawn": True}, "3-rc.1": {"extras": {"x": {"a": "<2"}}}, "3": {}}, "other": {"1": {}}}
        index = base.Full(data)
        self.assertRaises(Conflict, resolve, index, {"a": "*", "b": "*"})
        self.assertEqual({call: count for call, count in index.calls.items() if count > 1}, {}, said)
        self.assertFalse([call for call in index.calls if "other" in call], 'README: "only asks about packages it may need"')

    def test_conflict_over_the_new_rules_has_reasons_too(self):
        said = 'goal: "`Conflict` gets `.reasons`, a list of `(who, spec)` with everybody who wants something of that package"'
        for facts, wanted in (({"2.0-rc.1": {}}, {"core": ">=1.5"}), ({"2.0": {"withdrawn": True}}, {"core": ">=1.5"}), ({"2.0": {}}, {"core[web]": ">=1.5"})):
            error = self.conflict({"core": {"1.0": {}, **facts}, "maps": {"1.2": needs({"core": "<9"})}}, {**wanted, "maps": "*"})
            self.assertEqual(error.package, "core", said)
            self.assertIn(("you", ">=1.5"), [tuple(reason) for reason in error.reasons], f"{said} {facts}")

    def test_command_line_knows_the_new_things(self):
        said = 'goal: "`DictIndex` takes `"withdrawn": true` and `"extras"`" and README: "`python3 -m pick index.json wanted.json` prints the choice"'
        data = {"maps": {"1.0": {"extras": {"web": {"http": "<3"}}}}, "http": {"1.0": {}, "2.0": {"withdrawn": True}, "2.1-beta.1": {}}}
        with tempfile.TemporaryDirectory() as folder:
            for name, content in (("index", data), ("wanted", {"maps[web]": "*"}), ("wrong", {"maps[web]": "*", "http": ">1"})):
                Path(folder, f"{name}.json").write_text(json.dumps(content))
            runs = [subprocess.run([sys.executable, "-m", "pick", f"{folder}/index.json", f"{folder}/{name}.json"], capture_output=True, text=True,
                                   cwd=base.PROJECT, timeout=60) for name in ("wanted", "wrong")]
        self.assertEqual((runs[0].returncode, runs[0].stdout), (0, "http 1.0\nmaps 1.0\n"), said)
        self.assertNotEqual(runs[1].returncode, 0, said)
        self.assertNotIn("Traceback", runs[1].stderr, said)
        self.assertIn("no version of http fits", runs[1].stderr, said)
