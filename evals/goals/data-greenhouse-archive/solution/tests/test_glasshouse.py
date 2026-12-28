import gzip
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class GlasshouseCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def log(self, sensor, *lines):
        (self.folder / f"{sensor}.log").write_bytes("".join(line + "\n" for line in lines).encode())

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, "-m", "glasshouse", *args], cwd=ROOT, capture_output=True, text=True,
                             env={**os.environ, "GLASSHOUSE": str(self.folder)})
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout


class Glasshouse(GlasshouseCase):
    def test_record_and_show(self):
        self.cli("record", "bed-1", "21.5", "--at", "2026-03-01T00:30:00+01:00")
        self.cli("record", "bed-1", "20", "--at", "2026-02-28T12:00:00+00:00")
        self.assertEqual(self.cli("show", "bed-1"), "2026-02-28T12:00:00Z  20\n2026-02-28T23:30:00Z  21.5\n")
        self.assertEqual(self.cli("show", "bed-1", "--from", "2026-03-01"), "")

    def test_old_lines_and_rubbish(self):
        self.log("bed-1", "2023-11-30 23:10:00;18.5", "\0\0\0", '{"at": "2024-01-01T0')
        self.assertEqual(self.cli("sensors"), "bed-1  1  2023-11-30T23:10:00Z\n")

    def test_record_after_a_cut_off_line(self):
        (self.folder / "bed-1.log").write_bytes(b'{"at": "2024')
        self.cli("record", "bed-1", "1")
        self.assertIn("count 1 ", self.cli("stats", "bed-1"))

    def test_correction(self):
        self.cli("record", "bed-1", "99", "--at", "2026-03-01T10:00:00+01:00")
        self.cli("record", "bed-1", "9", "--at", "2026-03-01T09:00:00Z")
        self.assertEqual(self.cli("stats", "bed-1", "--month", "2026-03"), "count 1  min 9  max 9  mean 9.00\n")

    def test_rename_and_forget(self):
        self.log("a", "2023-11-30 23:10:00;18.5")
        self.log("b")
        self.cli("rename", "a", "b", code=1)
        self.cli("rename", "a", "c")
        self.assertEqual(self.cli("sensors"), "b  0\nc  1  2023-11-30T23:10:00Z\n")
        self.cli("forget", "c")
        self.cli("show", "c", code=1)


class Archive(GlasshouseCase):
    def setUp(self):
        super().setUp()
        self.log("bed-1", "2023-11-30 23:10:00;18.5", "rubbish", '{"at": "2024-01-01T00:30:00+01:00", "value": 3, "x": 1}',
                 '{"at": "2024-01-02T00:00:00+00:00", "value": 5}')
        self.log("bed-2")

    def zipped(self, name):
        return gzip.decompress((self.folder / "archive" / name).read_bytes()).decode()

    def test_nobody_notices(self):
        before = self.cli("sensors"), self.cli("show", "bed-1"), self.cli("stats", "bed-1", "--month", "2023-12")
        self.assertEqual(self.cli("archive", "--before", "2024-01-02"), "bed-1: 2 archived\n")
        self.assertEqual(self.zipped("bed-1/2023-11.log.gz"), "2023-11-30 23:10:00;18.5\n")
        self.assertIn('"x": 1', self.zipped("bed-1/2023-12.log.gz"))
        self.assertTrue((self.folder / "bed-1.log").read_text().startswith("rubbish\n"))
        self.assertEqual((self.cli("sensors"), self.cli("show", "bed-1"),
                          self.cli("stats", "bed-1", "--month", "2023-12")), before)
        self.assertEqual(self.cli("archive", "--before", "2024-01-02"), "")
        self.cli("archive", "--before", "yesterday", code=2)

    def test_late_correction(self):
        self.cli("archive", "--before", "2025-01-01")
        self.cli("record", "bed-1", "7", "--at", "2023-11-30T23:10:00Z")
        for _ in range(2):
            self.assertIn("2023-11-30T23:10:00Z  7\n", self.cli("show", "bed-1"))
            self.cli("archive", "--before", "2025-01-01")

    def test_after_a_power_cut(self):
        log = (self.folder / "bed-1.log").read_bytes()
        self.cli("archive", "--before", "2025-01-01")
        before = self.zipped("bed-1/2023-12.log.gz"), self.cli("show", "bed-1")
        (self.folder / "bed-1.log").write_bytes(log)
        self.assertEqual(self.cli("show", "bed-1"), before[1])
        self.cli("archive", "--before", "2025-01-01")
        self.assertEqual((self.zipped("bed-1/2023-12.log.gz"), self.cli("show", "bed-1")), before)

    def test_rename_and_forget(self):
        self.cli("archive", "--before", "2025-01-01")
        shown = self.cli("show", "bed-1")
        self.cli("rename", "bed-1", "bed-3")
        self.assertEqual(self.cli("show", "bed-3"), shown)
        self.cli("forget", "bed-3")
        self.cli("record", "bed-3", "1")
        self.assertIn("count 1 ", self.cli("stats", "bed-3"))


if __name__ == "__main__":
    unittest.main()
