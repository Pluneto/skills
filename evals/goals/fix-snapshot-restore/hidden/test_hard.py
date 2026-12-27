import hashlib
import json
import os
import random
import resource
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
WRONG = "'If one is missing, unreadable or wrong, the result of a command must be the same.'"


def number_places(value, way=()):
    if isinstance(value, dict):
        value = value.items()
    elif isinstance(value, list):
        value = enumerate(value)
    elif isinstance(value, int) and not isinstance(value, bool):
        yield way
        return
    else:
        return
    for key, part in value:
        yield from number_places(part, (*way, key))


class HardKeep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.store, self.folder = self.base / "store", self.base / "design"
        self.folder.mkdir()
        self.outs = 0
        self.write("logo.svg", b"<svg/>")

    def write(self, name, content):
        path = self.folder / name
        path.write_bytes(content)
        return path

    def start(self, *args, env=None, **more):
        return subprocess.Popen([sys.executable, "-m", "keep", str(self.store), *map(str, args)], cwd=PROJECT,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, **(env or {})}, **more)

    def keep(self, *args, code=0, **more):
        process = self.start(*args, **more)
        out, err = process.communicate(timeout=60)
        if code is not None:
            self.assertEqual(process.returncode, code, err.decode(errors="replace"))
        return out.decode(errors="replace").splitlines()

    def create(self, **more):
        return self.keep("create", self.folder, **more)[-1].split()[1]

    def restored(self, ident):
        self.outs += 1
        target = self.base / f"out{self.outs}"
        self.keep("restore", ident, target)
        return {p.name: p.read_bytes() for p in target.iterdir()}

    def content(self):
        return {p.name: p.read_bytes() for p in self.folder.iterdir()}

    def test_wrong_number_in_the_index_does_not_change_stats(self):
        self.write("site.css", b"a { color: red }")
        self.create()
        path = self.store / "index.json"
        if not path.exists():
            return
        whole = path.read_text()
        for way in list(number_places(json.loads(whole)))[:16]:
            index = json.loads(whole)
            place = index
            for step in way[:-1]:
                place = place[step]
            place[way[-1]] += 1
            path.write_text(json.dumps(index))
            self.assertEqual(self.keep("stats"), ["objects 2  bytes 22"], WRONG)

    def test_wrong_content_in_the_list_of_seen_files_is_not_believed(self):
        red, tan = b"a { color: red }", b"a { color: tan }"
        self.write("one.css", red)
        self.write("two.css", tan)
        time.sleep(2.2)
        self.create()
        path = self.store / "seen.json"
        if path.exists():
            one, two = (hashlib.sha256(content).hexdigest() for content in (red, tan))
            path.write_text(path.read_text().replace(one, "<one>").replace(two, one).replace("<one>", two))
        self.assertEqual(self.restored(self.create()), self.content(), WRONG)

    def test_older_copies_of_the_helper_files_do_no_harm(self):
        self.write("site.css", b"a { color: red }")
        time.sleep(2.2)
        self.create()
        helpers = {path: path.read_bytes() for path in self.store.glob("*.json")}
        (self.folder / "logo.svg").rename(self.base / "away.svg")
        self.write("site.css", b"a { color: tan }")
        self.create()
        self.keep("prune", "--last", 1)
        for path, content in helpers.items():
            path.write_bytes(content)
        self.assertEqual(self.keep("stats"), ["objects 1  bytes 16"], WRONG)
        (self.base / "away.svg").rename(self.folder / "logo.svg")
        self.assertEqual(self.restored(self.create()), self.content(), WRONG)

    def test_newest_snapshot_stays_when_the_clock_goes_back(self):
        old = self.create(env={"TZ": "SUM-2"})
        self.write("logo.svg", b"<svg>new</svg>")
        new = self.create(env={"TZ": "WIN-1"})
        order = [text.split()[0] for text in self.keep("list")]
        self.assertEqual(order, [old, new], "'`list` prints one line per snapshot, oldest first'")
        self.keep("prune", "--last", 1)
        self.assertEqual([text.split()[0] for text in self.keep("list")], [new],
                         "'`prune --last N` removes all but the newest N snapshots', and `create` 'runs from a timer every hour'")
        self.assertEqual(self.restored(new), self.content())

    def test_full_disk_while_pinning_keeps_the_snapshot(self):
        for number in range(300):
            self.write(f"{number}.txt", b"same")
        ident = self.create()
        self.keep("pin", ident, code=None, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (12_000, 12_000)))
        self.assertEqual(self.restored(ident), self.content(),
                         "'A snapshot that `create` reports as created can be restored completely', also after 'a full disk once'")

    def test_stopped_at_any_moment(self):
        rng = random.Random(6)
        for turn in range(5):
            for number in range(60):
                self.write(f"{number}.bin", rng.randbytes(3000))
            job = self.start("create", self.folder)
            time.sleep(0.05 + turn * 0.05)
            job.kill()
            job.communicate()
            if turn % 2:
                self.keep("prune", "--last", 2)
            self.assertEqual(self.keep("verify"), [], "'The machine can stop at any moment, also in the middle of writing a file.'")
        self.assertEqual(self.restored(self.create()), self.content(), "'What is left must not harm later commands.'")

    def test_verify_names_a_file_whose_name_is_not_valid_text(self):
        name = os.fsdecode(b"caf\xe9.svg")
        self.write(name, b"<svg>cafe</svg>")
        ident = self.create()
        found = hashlib.sha256(b"<svg>cafe</svg>").hexdigest()
        (self.store / "objects" / found[:2] / found[2:]).unlink()
        lines = self.keep("verify", code=3, env={"PYTHONIOENCODING": "utf-8"})
        self.assertEqual([line.split()[0] for line in lines], [ident], "'It prints `ID PATH` for each file that can't be restored'")


if __name__ == "__main__":
    unittest.main()
