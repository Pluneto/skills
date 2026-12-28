import gzip
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
START = datetime(2026, 11, 2, tzinfo=timezone.utc)
SAME = "'The numbers and the layout must stay the same to the last character, for every log we can feed it today.'"
MEMORY = "'A log with a million lines from a few hundred visitors has to stay below 100 MB' and 'memory no longer grows with the number of lines'"

MEASURE = """
import resource, subprocess, sys
code = subprocess.run([sys.executable, "-m", "accessreport", *sys.argv[1:]]).returncode
print(code, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, file=sys.stderr)
"""


def line(seconds, path="/", address="192.0.2.1", browser="Mozilla/5.0"):
    time = START + timedelta(seconds=seconds)
    return f'{address} - - [{time:%d/%b/%Y:%H:%M:%S} +0000] "GET {path} HTTP/1.1" 200 10 "-" "{browser}" 0.010'


class HardReport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, data):
        path = self.folder / name
        path.write_bytes(data if isinstance(data, bytes) else "".join(f"{text}\n" for text in data).encode())
        return path

    def run_cli(self, *args, code=0, stdin=b""):
        run = subprocess.run([sys.executable, "-m", "accessreport", *map(str, args)], cwd=PROJECT, input=stdin, capture_output=True,
                             timeout=60, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stderr.decode()[-500:])
        return run.stdout.decode()

    def numbers(self, out):
        found = {}
        for text in out.splitlines():
            name, _, value = text.partition("  ")
            found.setdefault(name, []).append(value.strip())
        return found

    def measured(self, path, *args):
        with open(self.folder / "out", "wb") as out:
            run = subprocess.run([sys.executable, "-c", MEASURE, str(path), *args], cwd=PROJECT, stdout=out, stderr=subprocess.PIPE, text=True)
        code, used = map(int, run.stderr.splitlines()[-1].split())
        self.assertEqual(code, 0, run.stderr[-500:])
        self.assertLess(used / 1024, 100, MEMORY)
        return (self.folder / "out").read_text()

    def orders(self, amount):
        path, rest = self.folder / "big.log", "/documents/invoice-with-delivery-note" * 11
        days = [(START - timedelta(days=n)).strftime("%d/%b/%Y") for n in range(120)]
        with open(path, "w") as file:
            for n in range(amount):
                file.write(f'192.0.2.{n // 2880} - - [{days[n % 120]}:{n // 120 % 24:02}:{n % 2:02}:00 +0000] "GET /orders/{n:09}{rest} HTTP/1.1" '
                           '200 1 "-" "Mozilla/5.0" 0.010\n')
        return path, rest

    def test_memory_when_no_two_lines_are_alike(self):
        path, rest = self.orders(170_000)
        out = self.measured(path, "--top", "1")
        self.assertTrue(out.startswith("requests        170000\npage views      170000\nvisitors        60\nvisits          170000\n"), out)
        self.assertTrue(out.endswith(f"top pages\n     1  /orders/000000000{rest}\n"), out)

    def test_memory_when_all_pages_are_listed(self):
        path, rest = self.orders(120_000)
        lines = self.measured(path, "--top", "1000000").splitlines()
        self.assertEqual(lines[-120_000:], [f"     1  /orders/{n:09}{rest}" for n in range(120_000)], "'`--top N` shows N pages instead of 10'")

    def test_input_that_can_be_read_only_once(self):
        pipe = self.folder / "pipe"
        os.mkfifo(pipe)
        writer = threading.Thread(target=lambda: pipe.write_bytes(f"{line(86_400 + 60)}\nrubbish\n".encode()), daemon=True)
        writer.start()
        out = self.run_cli(pipe, "-", "--by", "day", stdin=f"{line(86_400 - 60)}\n{line(5)}".encode())
        writer.join(10)
        self.assertEqual([self.numbers(out)[name] for name in ("== 2026-11-02 ==", "== 2026-11-03 ==", "requests", "visits", "unreadable lines")],
                         [[""], [""], ["2", "1"], ["2", "0"], ["1"]], "'A file can be plain or `.gz`, and `-` is standard input', and " + SAME)

    def test_only_a_line_feed_ends_a_line(self):
        names = ["a\rb", "a\x1cb", "a\u2028b", "a\x85b", "a\r\rb", "Zo\u00eb \U0001f600"]
        path = self.file("a.log", "\r\n".join(line(n, browser=names[n % 6]) for n in range(6000)).encode())
        out = self.numbers(self.run_cli(path))
        self.assertEqual((out["requests"], out["visitors"], out.get("unreadable lines")), (["6000"], ["6"], None), SAME)

    def test_late_line_moves_the_start_of_a_visit_to_the_day_before(self):
        day = 86_400
        path = self.file("a.log", [line(day + 1500), line(day + 3000), line(2 * day + 100), line(day - 1000), line(day + 200)])
        self.assertEqual(self.numbers(self.run_cli(path, "--by", "day"))["visits"], ["1", "0", "1"],
                         "'A visit belongs to the day on which it starts' and 'It is the time in the log that counts, not the order of the lines'")

    def test_gz_made_of_parts(self):
        one, two = (gzip.compress("".join(line(n, f"/{n}") + "\n" for n in range(start, start + 2000)).encode()) for start in (0, 2000))
        self.assertEqual(self.numbers(self.run_cli(self.file("a.gz", one + two)))["requests"], ["4000"], SAME)
        self.assertEqual(self.numbers(self.run_cli(self.file("b.gz", one + two[:6])))["requests"], ["2000"],
                         "'A `.gz` file that ends in the middle, because it is still being written, is counted as far as it can be read.'")
        self.assertEqual(self.run_cli(self.file("c.gz", one + b"rubbish" * 9), "--by", "day", code=2), "", SAME)

    def test_equal_pages_are_ordered_within_each_day(self):
        day = 86_400
        hits = [(day + 5, "/b"), (9, "/a"), (day + 1, "/a"), (3, "/c"), (1, "/b"), (day + 2, "/c?x"), (7, "/c/")]
        out = self.run_cli(self.file("a.log", [line(*hit) for hit in hits]), "--by", "day")
        pages = [text.split()[1] for text in out.splitlines() if text.startswith("     ")]
        self.assertEqual(pages, ["/c", "/a", "/b", "/b", "/a", "/c"],
                         "'It prints the same report once per day' and 'in the order in which they first appear in the input'")


if __name__ == "__main__":
    unittest.main()
