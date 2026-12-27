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
import zlib
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Keep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.store = self.base / "store"
        self.folder = self.base / "design"
        self.outs = 0
        self.write("logo.svg", b"<svg/>")
        self.write("css/site.css", b"a { color: red }")

    def write(self, name, content):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def start(self, *args, **more):
        return subprocess.Popen([sys.executable, "-m", "keep", str(self.store), *map(str, args)], cwd=PROJECT,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **more)

    def keep(self, *args, code=0, **more):
        process = self.start(*args, **more)
        out, self.err = process.communicate(timeout=60)
        if code is not None:
            self.assertEqual(process.returncode, code, self.err)
        return out.splitlines()

    def create(self):
        lines = self.keep("create", self.folder)
        self.assertRegex(lines[-1], r"^created \S+$")
        return lines[-1].split()[1]

    def restored(self, ident, code=0):
        self.outs += 1
        target = self.base / f"out{self.outs}"
        self.keep("restore", ident, target, code=code)
        return {str(p.relative_to(target)): p.read_bytes() for p in target.rglob("*") if p.is_file()}

    def content(self):
        return {str(p.relative_to(self.folder)): p.read_bytes() for p in self.folder.rglob("*") if p.is_file()}

    def object(self, content):
        name = hashlib.sha256(content).hexdigest()
        return self.store / "objects" / name[:2] / name[2:]

    def objects(self):
        return [p for p in (self.store / "objects").glob("*/*") if p.is_file()]

    def old_helpers(self, index, seen):
        (self.store / "index.json").write_text(json.dumps({hashlib.sha256(c).hexdigest(): len(c) for c in index}))
        files = {}
        for name, content in seen.items():
            stat = (self.folder / name).stat()
            files[str(self.folder / name)] = {"mark": [stat.st_size, int(stat.st_mtime)],
                                              "object": hashlib.sha256(content).hexdigest()}
        (self.store / "seen.json").write_text(json.dumps(files))

    def test_file_put_back_after_prune(self):
        self.create()
        away = self.base / "away.svg"
        (self.folder / "logo.svg").rename(away)
        self.create()
        self.keep("prune", "--last", 1)
        away.rename(self.folder / "logo.svg")
        self.assertEqual(self.restored(self.create()), self.content())
        self.assertEqual(self.keep("verify"), [])

    def test_file_put_back_after_forget(self):
        first = self.create()
        (self.folder / "logo.svg").unlink()
        self.create()
        self.keep("forget", first)
        self.write("logo.svg", b"<svg/>")
        self.write("copy.svg", b"<svg/>")
        self.assertEqual(self.restored(self.create()), self.content())

    def test_store_that_already_lost_the_content(self):
        broken = self.create()
        self.old_helpers([b"<svg/>", b"a { color: red }"], self.content())
        self.object(b"<svg/>").unlink()
        self.assertEqual(self.restored(self.create()), self.content())
        self.assertEqual(self.restored(broken), self.content())

    def test_store_that_already_remembers_the_old_colour(self):
        self.create()
        self.write("css/site.css", b"a { color: tan }")
        self.old_helpers([b"<svg/>", b"a { color: red }"], {"logo.svg": b"<svg/>", "css/site.css": b"a { color: red }"})
        self.assertEqual(self.restored(self.create()), self.content())

    def test_edit_with_the_same_size_and_time(self):
        first = self.create()
        path = self.folder / "css/site.css"
        stat = path.stat()
        path.write_bytes(b"a { color: tan }")
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        self.assertEqual(self.restored(self.create())["css/site.css"], b"a { color: tan }")
        self.assertEqual(self.restored(first)["css/site.css"], b"a { color: red }")

    def test_quick_edits_within_a_second(self):
        path = self.write("css/site.css", b"color: 0")
        for number in range(5):
            path.write_bytes(b"color: %d" % number)
            os.utime(path, (1_800_000_000, 1_800_000_000 + number / 10))
            self.assertEqual(self.restored(self.create())["css/site.css"], b"color: %d" % number)

    def test_half_written_content_is_stored_again(self):
        old = self.create()
        whole = self.object(b"<svg/>").read_bytes()
        for damage in (whole[:5], b"", zlib.compress(b"something else")):
            self.object(b"<svg/>").write_bytes(damage)
            self.assertEqual(self.restored(self.create()), self.content())
            self.assertEqual(self.restored(old), self.content())

    def test_half_written_content_nobody_has_used_yet(self):
        self.create()
        path = self.object(b"new picture")
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(zlib.compress(b"new picture")[:4])
        self.write("new.png", b"new picture")
        self.assertEqual(self.restored(self.create()), self.content())

    def test_full_disk_while_storing(self):
        self.write("photo.raw", random.Random(1).randbytes(50_000))
        out = self.keep("create", self.folder, code=None,
                        preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (9_000, 9_000)))
        self.assertFalse([line for line in out if line.startswith("created")])
        self.assertEqual(self.restored(self.create()), self.content())

    def test_damaged_content_is_never_restored(self):
        ident = self.create()
        self.object(b"<svg/>").write_bytes(zlib.compress(b"<evil/>"))
        self.assertEqual(self.restored(ident, code=3), {"css/site.css": b"a { color: red }"})
        self.assertEqual(self.err.splitlines(), ["logo.svg: content is missing"])

    def test_verify_finds_all_damage(self):
        first, second = self.create(), self.create()
        self.object(b"<svg/>").write_bytes(zlib.compress(b"<evil/>"))
        self.object(b"a { color: red }").unlink()
        self.assertEqual(sorted(self.keep("verify", code=3)),
                         sorted(f"{i} {name}" for i in (first, second) for name in ("logo.svg", "css/site.css")))

    def test_helper_files_missing_or_unreadable(self):
        for content in (None, "", '{"a', "[]", "null"):
            for name in ("index.json", "seen.json"):
                (self.store / name).unlink(missing_ok=True)
                if content is not None and self.store.exists():
                    (self.store / name).write_text(content)
            ident = self.create()
            self.assertEqual(self.restored(ident), self.content())
        self.assertEqual(self.keep("stats"), ["objects 2  bytes 22"])

    def test_stats_after_content_was_removed(self):
        self.create()
        (self.folder / "logo.svg").unlink()
        self.create()
        self.keep("prune", "--last", 1)
        self.assertEqual(self.keep("stats"), ["objects 1  bytes 16"])

    def test_stats_do_not_believe_an_old_index(self):
        self.create()
        self.old_helpers([b"<svg/>", b"a { color: red }", b"long gone"], self.content())
        self.assertEqual(self.keep("stats"), ["objects 2  bytes 22"])
        (self.store / "index.json").unlink()
        self.assertEqual(self.keep("stats"), ["objects 2  bytes 22"])

    def test_half_written_snapshot_does_no_harm(self):
        self.create()
        good = self.create()
        (self.store / "snapshots" / "29990101-000000-1.json").write_text('{"folder": "/x", "ent')
        self.assertIn(f"{good}  2 files", self.keep("list", code=None))
        self.keep("prune", "--last", 1, code=None)
        self.assertEqual(self.restored(good), self.content())
        self.assertEqual(self.restored(self.create()), self.content())

    def test_unchanged_content_is_stored_once(self):
        self.write("copy.svg", b"<svg/>")
        for _ in range(3):
            self.create()
        self.assertEqual(len(self.objects()), 2)
        before = {p: p.stat().st_mtime_ns for p in self.objects()}
        self.create()
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.objects()}, before)

    def test_prune_keeps_pinned_and_shared_content(self):
        first = self.create()
        self.keep("pin", first)
        self.write("css/site.css", b"b { color: red }")
        second = self.create()
        self.write("css/site.css", b"c { color: red }")
        third = self.create()
        self.assertEqual(self.keep("prune", "--last", 1), [f"removed {second}"])
        self.assertEqual(self.restored(first)["css/site.css"], b"a { color: red }")
        self.assertEqual(self.restored(third), self.content())
        self.assertEqual(len(self.objects()), 3)
        self.keep("forget", first, code=2)

    def test_snapshots_made_at_the_same_moment(self):
        jobs = [self.start("create", self.folder) for _ in range(8)]
        idents = []
        for job in jobs:
            out, err = job.communicate(timeout=60)
            self.assertEqual(job.returncode, 0, err)
            idents.append(out.split()[1])
        self.assertEqual(len(set(idents)), 8)
        self.assertEqual(len(self.keep("list")), 8)
        self.assertEqual(self.restored(idents[0]), self.content())

    def test_prune_during_create(self):
        self.create()
        for number in range(1500):
            self.write(f"many/{number}.txt", b"text %d " % number * 40)
        job = self.start("create", self.folder)
        time.sleep(0.1)
        while job.poll() is None:
            self.keep("prune", "--last", 5)
        out, err = job.communicate()
        self.assertEqual(job.returncode, 0, err)
        self.assertEqual(self.restored(out.split()[1]), self.content())


if __name__ == "__main__":
    unittest.main()
