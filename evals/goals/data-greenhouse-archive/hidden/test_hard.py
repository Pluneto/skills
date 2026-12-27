import gzip
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
POWER = '"Whenever that happens, all readings must still be there afterwards, and running `archive` again must finish the job."'


def reading(at, value):
    return f'{{"at": "{at}", "value": {value}}}\n'.encode()


def many(count, year=2025):
    return b"".join(reading(f"{year}-{1 + n % 11:02}-{1 + n // 11 % 28:02}T{n // 308 % 24:02}:{n // 7392:02}:00+00:00", n % 40)
                    for n in range(count))


class ArchiveUnderPressure(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()

    def start(self, *args, limit=None):
        def limited():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
        return subprocess.Popen([sys.executable, "-m", "glasshouse", *args], cwd=PROJECT, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, preexec_fn=limited if limit else None,
                                env={**os.environ, "GLASSHOUSE": str(self.data), "PYTHONDONTWRITEBYTECODE": "1"})

    def cli(self, *args, code=0, msg=""):
        run = self.start(*args)
        out, err = run.communicate(timeout=60)
        self.assertEqual(run.returncode, code, f"{msg}\n{out}{err}")
        return out

    def log(self, sensor, content):
        (self.data / f"{sensor}.log").write_bytes(content)

    def zipped(self, sensor, month):
        return gzip.decompress((self.data / "archive" / sensor / f"{month}.log.gz").read_bytes())

    def files(self):
        return {path for path in self.data.rglob("*") if ".locks" not in path.parts}

    def has_readings(self, path):
        content = path.read_bytes()
        if content.startswith(b"\x1f\x8b"):
            try:
                content = gzip.decompress(content)
            except (OSError, EOFError, zlib.error):
                return True
        return b'"at"' in content

    def cuts(self, *waits):
        full = self.data.with_name("full")
        shutil.copytree(self.data, full)
        for wait in waits:
            shutil.rmtree(self.data)
            shutil.copytree(full, self.data)
            before = {path for path in self.files() if path.is_file()}
            run = self.start("archive", "--before", "2026-01-01")
            while run.poll() is None and not any(path.is_file() for path in self.files() - before):
                time.sleep(0.0005)
            time.sleep(wait)
            run.kill()
            run.communicate()
            yield wait

    def test_lines_are_kept_as_they_were(self):
        at = "2026-01-05T10:00:00+00:00"
        lines = [reading(at, 1), reading(at, 2), reading("2026-01-03T10:00:00+00:00", 5), reading(at, 1),
                 b'{"value": 7.50,  "at": "2026-01-04 10:00:00Z", "x": "\\u00e9"}\n']
        self.log("a", b"".join(lines))
        self.assertEqual(self.cli("archive", "--before", "2026-02-01"), "a: 5 archived\n", '"the number is the lines moved"')
        self.assertEqual(self.zipped("a", "2026-01"), b"".join(lines), '"with the lines as they were in the log"')

    def test_full_card(self):
        rule = '"No reading may get lost"'
        self.log("a", many(9000))
        self.log("b", reading("2025-01-01T00:00:00+00:00", 1))
        expected = self.cli("show", "a")
        for limit in (100, 1500, 100000):
            run = self.start("archive", "--before", "2025-12-05", limit=limit)
            run.communicate(timeout=60)
            self.assertEqual(self.cli("show", "a"), expected, rule)
        self.cli("archive", "--before", "2026-01-01", msg=rule)
        self.assertEqual((self.cli("show", "a"), (self.data / "a.log").read_bytes()), (expected, b""), rule)

    def test_rename_after_a_power_cut(self):
        self.log("a", many(2500))
        shown = self.cli("show", "a")
        for part in self.cuts(0.004, 0.05):
            self.cli("rename", "a", "b")
            self.assertEqual(self.cli("show", "b"), shown, f"{POWER} {part}")
            self.cli("archive", "--before", "2026-01-01")
            self.assertEqual((self.cli("show", "b"), self.cli("sensors").count("\n")), (shown, 1), f"{POWER} {part}")
            self.cli("record", "a", "1", "--at", "2026-01-01T00:00:00Z")
            self.assertEqual(self.cli("show", "a").count("\n"), 1, '"does the same as if nothing had been archived"')

    def test_forget_after_a_power_cut(self):
        rule = '"`forget` deletes everything we have from a sensor."'
        self.log("a", many(2500))
        for part in self.cuts(0, 0.008, 0.03, 0.08):
            self.cli("forget", "a")
            left = [p for p in self.data.rglob("*") if p.is_file() and self.has_readings(p)]
            self.assertEqual(left, [], f"{rule} {part}")
            self.cli("archive", "--before", "2026-01-01")
            self.cli("record", "a", "1", "--at", "2025-01-01T00:00:00Z")
            self.assertEqual(self.cli("show", "a"), "2025-01-01T00:00:00Z  1\n", f"{rule} {part}")

    def test_correction_after_a_power_cut(self):
        self.log("a", many(2500))
        for part in self.cuts(0.004, 0.05):
            self.cli("record", "a", "77", "--at", "2025-01-01T01:00:00+01:00")
            for _ in range(2):
                out = self.cli("show", "a")
                self.assertTrue(out.startswith("2025-01-01T00:00:00Z  77\n"), '"the one that came in later is a correction"')
                self.assertEqual(out.count("\n"), 2500, f"{POWER} {part}")
                self.cli("archive", "--before", "2026-01-01")
            self.assertEqual((self.data / "a.log").read_bytes(), b"", f"{POWER} {part}")

    def test_two_archives_at_the_same_moment(self):
        rule = '"No reading may get lost" and "`<number>` is the lines moved"'
        for sensor in ("a", "b", "c"):
            self.log(sensor, many(3000))
        shown = self.cli("show", "b")
        runs = [self.start("archive", "--before", day) for day in ("2025-07-01", "2026-01-01", "2026-01-01")]
        out = "".join(run.communicate(timeout=60)[0] for run in runs)
        out += self.cli("archive", "--before", "2026-01-01", msg=rule)
        self.assertEqual([self.cli("show", sensor) for sensor in ("a", "b", "c")], [shown] * 3, rule)
        self.assertEqual(sum(int(line.split()[1]) for line in out.splitlines()), 9000, rule)

    def test_sensors_in_the_order_of_their_names(self):
        for sensor in ("a1", "a-2", "a", "b"):
            self.log(sensor, reading("2025-05-05T10:00:00+00:00", 1))
        self.log("a0", b"rubbish\n")
        self.assertEqual(self.cli("archive", "--before", "2026-01-01").splitlines(),
                         [f"{sensor}: 1 archived" for sensor in ("a", "a-2", "a1", "b")], '"sorted by name"')

    def test_last_moment_before_midnight(self):
        self.log("a", reading("2025-12-31T23:59:59.999999+00:00", 1) + reading("2026-01-01T00:00:00+00:00", 2)
                 + reading("2026-01-01T05:29:59+05:30", 3))
        self.assertEqual(self.cli("archive", "--before", "2026-01-01"), "a: 2 archived\n", '"all readings from before that day"')
        self.assertEqual(self.zipped("a", "2025-12").count(b"\n"), 2, '"Days and months are always meant in UTC"')
