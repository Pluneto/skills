import gzip
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def reading(at, value, more=""):
    return f'{{"at": "{at}", "value": {value}{more}}}\n'


class Archive(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        self.data.mkdir()

    def log(self, sensor, *lines):
        (self.data / f"{sensor}.log").write_bytes(b"".join(line if isinstance(line, bytes) else line.encode() for line in lines))

    def start(self, *args):
        return subprocess.Popen([sys.executable, "-m", "glasshouse", *args], cwd=PROJECT, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env={**os.environ, "GLASSHOUSE": str(self.data)})

    def cli(self, *args, code=0):
        run = self.start(*args)
        out, err = run.communicate(timeout=60)
        self.assertEqual(run.returncode, code, out + err)
        return out

    def zipped(self, sensor, month):
        return gzip.decompress((self.data / "archive" / sensor / f"{month}.log.gz").read_bytes()).decode().splitlines()

    def months(self, sensor):
        return sorted(p.name for p in (self.data / "archive" / sensor).iterdir())

    def year(self, sensor, each):
        self.log(sensor, *(reading(f"2025-{month:02}-{1 + n % 28:02}T{n // 28 % 24:02}:{n // 672:02}:00+00:00", n % 40)
                           for month in range(1, 13) for n in range(each)))

    def test_files_and_output(self):
        self.log("b", reading("2026-01-05T10:00:00+00:00", 1), reading("2026-02-05T10:00:00+00:00", 2, ', "battery": 80'),
                 reading("2026-03-05T10:00:00+00:00", 3))
        self.log("a", "2023-11-30 23:10:00;18.5\n")
        self.log("c", reading("2026-03-01T00:00:00+00:00", 4))
        self.assertEqual(self.cli("archive", "--before", "2026-03-01"), "a: 1 archived\nb: 2 archived\n")
        self.assertEqual((self.months("a"), self.months("b")), (["2023-11.log.gz"], ["2026-01.log.gz", "2026-02.log.gz"]))
        self.assertEqual(self.zipped("a", "2023-11"), ["2023-11-30 23:10:00;18.5"])
        self.assertEqual(self.zipped("b", "2026-02"), ['{"at": "2026-02-05T10:00:00+00:00", "value": 2, "battery": 80}'])
        self.assertEqual((self.data / "b.log").read_text(), reading("2026-03-05T10:00:00+00:00", 3))
        self.assertEqual(self.cli("archive", "--before", "2026-03-01"), "")

    def test_days_and_months_are_utc(self):
        self.log("a", reading("2026-03-01T00:30:00+01:00", 1), reading("2026-02-28T23:30:00-05:00", 2),
                 reading("2026-02-01T00:10:00+02:00", 3))
        self.assertEqual(self.cli("archive", "--before", "2026-03-01"), "a: 2 archived\n")
        self.assertEqual(self.months("a"), ["2026-01.log.gz", "2026-02.log.gz"])
        self.assertEqual((self.data / "a.log").read_text(), reading("2026-02-28T23:30:00-05:00", 2))

    def test_other_commands_print_the_same(self):
        self.log("a", reading("2026-02-10T10:00:00+00:00", 5), reading("2026-01-10T10:00:00+00:00", 7), "2023-11-30 23:10:00;18.5\n",
                 reading("2026-03-10T10:00:00+00:00", 9), reading("2026-02-10T11:00:00+01:00", 6))
        self.log("b", reading("2026-01-10T10:00:00+00:00", 7))
        asked = [("show", "a"), ("show", "a", "--from", "2026-01-10", "--to", "2026-02-10"), ("stats", "a"),
                 ("stats", "a", "--month", "2026-02"), ("sensors",), ("show", "b"), ("stats", "b")]
        before = [self.cli(*args) for args in asked]
        for day in ("2026-02-01", "2026-03-01", "2026-04-01"):
            self.cli("archive", "--before", day)
            self.assertEqual([self.cli(*args) for args in asked], before)

    def test_late_readings_join_their_month(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1), reading("2026-01-20T10:00:00+00:00", 2))
        self.cli("archive", "--before", "2026-01-10")
        self.cli("record", "a", "3", "--at", "2026-01-01T10:00:00Z")
        shown = "2026-01-01T10:00:00Z  3\n2026-01-05T10:00:00Z  1\n2026-01-20T10:00:00Z  2\n"
        self.assertEqual(self.cli("show", "a"), shown)
        self.assertEqual(self.cli("archive", "--before", "2026-02-01"), "a: 2 archived\n")
        self.assertEqual(self.cli("show", "a"), shown)
        self.assertEqual((self.months("a"), len(self.zipped("a", "2026-01"))), (["2026-01.log.gz"], 3))

    def test_corrections_of_archived_readings(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 99))
        self.cli("archive", "--before", "2026-02-01")
        for value in ("9", "99", "8"):
            self.cli("record", "a", value, "--at", "2026-01-05T11:00:00+01:00")
            for _ in range(2):
                self.assertEqual(self.cli("show", "a"), f"2026-01-05T10:00:00Z  {value}\n")
                self.cli("archive", "--before", "2026-02-01")

    def test_correction_back_to_the_first_value(self):
        at = "2026-01-05T10:00:00+00:00"
        self.log("a", reading(at, 1), reading(at, 2), reading(at, 1))
        self.cli("archive", "--before", "2026-02-01")
        self.assertEqual(self.cli("show", "a"), "2026-01-05T10:00:00Z  1\n")

    def test_unreadable_lines_stay_in_the_log(self):
        rubbish = [b"\0\0\xff\xfe\n", b'{"at": "2026-01-05T10:0\n', b"\n"]
        self.log("a", rubbish[0], reading("2026-01-05T10:00:00+00:00", 1), rubbish[1], reading("2026-01-06T10:00:00+00:00", 2),
                 rubbish[2], b'{"at": "2026-01-07')
        self.assertEqual(self.cli("archive", "--before", "2026-02-01"), "a: 2 archived\n")
        self.assertEqual((self.data / "a.log").read_bytes(), b"".join(rubbish) + b'{"at": "2026-01-07')
        self.cli("record", "a", "3", "--at", "2026-01-08T10:00:00Z")
        self.assertIn("count 3 ", self.cli("stats", "a"))

    def test_last_line_without_an_end(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1).strip())
        self.cli("archive", "--before", "2026-02-01")
        self.cli("record", "a", "2", "--at", "2026-01-06T10:00:00Z")
        self.cli("archive", "--before", "2026-02-01")
        self.assertIn("count 2 ", self.cli("stats", "a"))
        self.assertEqual(len(self.zipped("a", "2026-01")), 2)

    def test_sensor_with_everything_archived(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1))
        self.log("b", reading("2026-02-05T10:00:00+00:00", 2))
        self.cli("archive", "--before", "2026-03-01")
        self.assertEqual(self.cli("sensors"), "a  1  2026-01-05T10:00:00Z\nb  1  2026-02-05T10:00:00Z\n")
        self.cli("rename", "a", "b", code=1)
        self.assertEqual(self.cli("show", "b"), "2026-02-05T10:00:00Z  2\n")

    def test_rename_takes_the_archive_along(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1), reading("2026-03-05T10:00:00+00:00", 2))
        self.cli("archive", "--before", "2026-02-01")
        shown = self.cli("show", "a")
        self.cli("rename", "a", "b")
        self.assertEqual(self.cli("show", "b"), shown)
        self.cli("record", "a", "5", "--at", "2026-01-09T10:00:00Z")
        self.assertEqual(self.cli("show", "a"), "2026-01-09T10:00:00Z  5\n")

    def test_forget_deletes_the_archive(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1))
        self.log("a-2", reading("2026-01-05T10:00:00+00:00", 1))
        self.cli("archive", "--before", "2026-02-01")
        self.cli("forget", "a")
        self.assertEqual(self.cli("sensors"), "a-2  1  2026-01-05T10:00:00Z\n")
        self.assertEqual([p for p in self.data.rglob("*") if p.is_file() and p.name.endswith(".gz") and "a-2" not in p.parts], [])
        self.cli("record", "a", "5", "--at", "2026-01-09T10:00:00Z")
        self.assertEqual(self.cli("show", "a"), "2026-01-09T10:00:00Z  5\n")

    def test_wrong_day(self):
        self.log("a", reading("2026-01-05T10:00:00+00:00", 1))
        for args in (("--before", "2026-02-30"), ("--before", "March"), ("--before", "2026-02"), ()):
            with self.subTest(args=args):
                self.cli("archive", *args, code=2)
        self.assertEqual([p.name for p in self.data.glob("*.log")], ["a.log"])
        self.assertIn("2026-01-05", (self.data / "a.log").read_text())

    def test_recording_while_archiving(self):
        self.year("a", 400)
        stop, sent, codes = threading.Event(), [[], [], []], []

        def record(number):
            while not stop.is_set():
                at = f"2025-01-{10 + number}T{len(sent[number]) // 60 % 24:02}:{len(sent[number]) % 60:02}:30Z"
                run = self.start("record", "a", "1", "--at", at)
                run.communicate()
                codes.append(run.returncode)
                sent[number].append(at)
        threads = [threading.Thread(target=record, args=(number,)) for number in range(3)]
        for thread in threads:
            thread.start()
        try:
            for month in range(2, 13):
                self.cli("archive", "--before", f"2025-{month:02}-01")
        finally:
            stop.set()
            for thread in threads:
                thread.join()
        self.assertEqual(set(codes), {0})
        shown = {line.split()[0] for line in self.cli("show", "a").splitlines()}
        self.assertEqual([at for part in sent for at in part if at not in shown], [])
        self.assertEqual(len(shown), 4800 + sum(map(len, sent)))

    def test_looking_while_archiving(self):
        self.year("a", 2500)
        self.cli("archive", "--before", "2026-01-01")
        newer = "".join(reading(f"2026-{month:02}-{day:02}T10:00:00+00:00", 1) for month in range(1, 13) for day in range(1, 29))
        with open(self.data / "a.log", "a") as log:
            log.write(newer)
        begin = time.monotonic()
        expected = self.cli("stats", "a")
        length = time.monotonic() - begin
        seen = []
        for month in range(2, 13):
            looking = []
            for number in range(6):
                run = self.start("stats", "a")
                time.sleep(length * (0.1 + 0.9 * (number * 11 + month - 2) / 66))
                run.send_signal(signal.SIGSTOP)
                looking.append(run)
            archiving = self.start("archive", "--before", f"2026-{month:02}-01")
            try:
                archiving.wait(1)
            except subprocess.TimeoutExpired:
                pass
            for run in looking:
                run.send_signal(signal.SIGCONT)
            seen += [run.communicate(timeout=60) for run in looking]
            self.assertEqual(archiving.communicate(timeout=60)[0], "a: 28 archived\n")
        self.assertEqual(set(seen), {(expected, "")})

    def test_power_cut_at_any_moment(self):
        self.year("a", 800)
        self.year("b", 800)
        full = self.data.with_name("full")
        shutil.copytree(self.data, full)
        expected = self.cli("stats", "a"), self.cli("stats", "b"), self.cli("sensors")
        begin = time.monotonic()
        self.cli("archive", "--before", "2025-12-01")
        length = time.monotonic() - begin
        for part in range(1, 11):
            shutil.rmtree(self.data)
            shutil.copytree(full, self.data)
            run = self.start("archive", "--before", "2025-12-01")
            time.sleep(length * part / 11)
            run.kill()
            run.communicate()
            for _ in range(2):
                self.assertEqual((self.cli("stats", "a"), self.cli("stats", "b"), self.cli("sensors")), expected, part)
                self.cli("archive", "--before", "2025-12-01")
            self.assertEqual([len((self.data / f"{name}.log").read_bytes().splitlines()) for name in "ab"], [800, 800])
