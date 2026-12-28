import gzip
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
START = datetime(2026, 11, 2, tzinfo=timezone.utc)
ROBOTS = ("Mozilla/5.0 (compatible; GoogleBot/2.1)", "SPIDER", "A Crawler 1")

MEASURE = """
import resource, subprocess, sys
code = subprocess.run([sys.executable, "-m", "accessreport", *sys.argv[1:]]).returncode
print(code, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, file=sys.stderr)
"""


def hit(seconds, path="/", address="192.0.2.1", status=200, size=100, browser="Mozilla/5.0", ms=10, method="GET", zone=0):
    return dict(time=START + timedelta(seconds=seconds), path=path, address=address, status=status, size=size, browser=browser,
                ms=ms, method=method, zone=zone)


def line(h):
    time = h["time"].astimezone(timezone(timedelta(hours=h["zone"]))).strftime("%d/%b/%Y:%H:%M:%S %z")
    return (f'{h["address"]} - - [{time}] "{h["method"]} {h["path"]} HTTP/1.1" {h["status"]} {h["size"]} "-" '
            f'"{h["browser"]}" {h["ms"] / 1000:.3f}')


def view(h):
    return h["method"] == "GET" and h["status"] in (200, 304) and not any(w in h["browser"].lower() for w in ("bot", "spider", "crawler"))


def visit_starts(hits):
    times = {}
    for h in filter(view, hits):
        times.setdefault((h["address"], h["browser"]), []).append(h["time"])
    return [now for found in times.values() for before, now in zip([None, *sorted(found)], sorted(found))
            if before is None or now - before > timedelta(minutes=30)]


def expected(hits, visits, top=10, unreadable=0):
    views = [h for h in hits if view(h)]
    ms = sorted(h["ms"] for h in hits) or [0]
    errors = 100 * sum(h["status"] >= 500 for h in hits) / len(hits) if hits else 0
    pages = Counter(h["path"].split("?")[0].rstrip("/") or "/" for h in views).most_common()[:top]
    return "\n".join([
        f"requests        {len(hits)}", f"page views      {len(views)}",
        f"visitors        {len({(h['address'], h['browser']) for h in views})}", f"visits          {visits}",
        f"bytes           {sum(h['size'] for h in hits if h['size'] != '-')}", f"median time     {ms[max(ceil(len(ms) * 0.5), 1) - 1]} ms",
        f"slowest 5%      {ms[max(ceil(len(ms) * 95 / 100), 1) - 1]} ms", f"errors          {errors:.1f}%",
        *([f"unreadable lines  {unreadable}"] if unreadable else []),
        *(["", "top pages"] if pages else []), *(f"{n:6}  {page}" for page, n in pages), ""])


def expected_days(hits, top=10, unreadable=0):
    starts = Counter(start.date() for start in visit_starts(hits))
    days = sorted({h["time"].date() for h in hits})
    parts = [f"== {day} ==\n" + expected([h for h in hits if h["time"].date() == day], starts[day], top) for day in days]
    return "\n".join(parts + ([f"unreadable lines  {unreadable}\n"] if unreadable else []))


def traffic(seed, amount, days=3):
    rng = random.Random(seed)
    return [hit(rng.randrange(days * 86_400), rng.choice(("/", "/news", "/news/", "/news?id=1", "/shop/a", "/shop/b?x", "/shop//")),
                f"192.0.2.{rng.randrange(8)}", rng.choice((200, 200, 200, 304, 404, 500, 503)), rng.choice((0, "-", 512, 40_000)),
                rng.choice(("Mozilla/5.0", "Mozilla/5.0", "Zoë", *ROBOTS)), rng.choice((1, 5, 12, 80, 2500)),
                rng.choice(("GET", "GET", "GET", "HEAD", "POST")), rng.choice((0, 1, -5, 5.5, 14))) for _ in range(amount)]


class Report(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, lines, end="\n"):
        path = self.folder / name
        data = "".join(text + end for text in lines).encode()
        path.write_bytes(gzip.compress(data) if name.endswith(".gz") else data)
        return path

    def run_cli(self, *args, code=0, stdin=b""):
        run = subprocess.run([sys.executable, "-m", "accessreport", *map(str, args)], cwd=PROJECT, input=stdin, capture_output=True,
                             timeout=60, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(run.returncode, code, run.stderr.decode()[-500:])
        self.err = run.stderr.decode()
        return run.stdout.decode()

    def report(self, hits, *args, **more):
        return self.run_cli(self.file("a.log", map(line, hits)), *args, **more)

    def test_mixed_traffic(self):
        for seed in range(4):
            hits = traffic(seed, 400)
            self.assertEqual(self.report(hits), expected(hits, len(visit_starts(hits))))

    def test_mixed_traffic_by_day(self):
        for seed in range(4, 8):
            hits = traffic(seed, 400)
            self.assertEqual(self.report(hits, "--by", "day"), expected_days(hits))

    def test_files_in_any_order(self):
        hits = sorted(traffic(9, 600, 1), key=lambda h: h["time"])
        parts = [self.file(f"{n}.log", map(line, hits[n * 200:n * 200 + 200])) for n in range(3)]
        for order in ((2, 1, 0), (1, 2, 0), (0, 2, 1)):
            given = [h for n in order for h in hits[n * 200:n * 200 + 200]]
            self.assertEqual(self.run_cli(*(parts[n] for n in order)), expected(given, len(visit_starts(hits))))

    def visits(self, *minutes):
        return next(text.split()[1] for text in self.report([hit(m * 60) for m in minutes]).splitlines() if text.startswith("visits"))

    def test_late_line_joins_two_visits(self):
        self.assertEqual([self.visits(0, 60, 30), self.visits(60, 0, 30), self.visits(0, 60, 29), self.visits(60, 30, 0, 45, 100, 75)],
                         ["1", "1", "2", "1"])

    def test_order_of_equal_pages(self):
        hits = [hit(9, "/c"), hit(1, "/b?1"), hit(5, "/a"), hit(2, "/a/"), hit(3, "/b/"), hit(4, "/d", status=404), hit(0, "/d")]
        self.assertTrue(self.report(hits, "--top", 3).endswith("top pages\n     2  /b\n     2  /a\n     1  /c\n"))

    def test_times_really_occurred(self):
        for amount in (1, 2, 19, 20, 21, 40):
            hits = [hit(n, ms=(amount - n) * 10) for n in range(amount)]
            self.assertEqual(self.report(hits), expected(hits, 1))

    def test_unreadable_and_empty_lines(self):
        good = line(hit(0))
        lines = [good, "", "  ", "rubbish", good.replace("Nov", "Foo"), good.replace("02/", "31/"), good + " more", good.replace('"GET', '"get')]
        self.assertEqual(self.run_cli(self.file("a.log", lines)), expected([hit(0)], 1, unreadable=5))
        self.assertEqual(self.run_cli(self.file("b.log", [good, good], "\r\n")), expected([hit(0)] * 2, 1))

    def test_strange_characters(self):
        path = self.folder / "a.log"
        good = line(hit(0)).encode()
        path.write_bytes(good.replace(b"Mozilla", b"\xff\xe2\x82") + b"\n" + good.replace(b"Mozilla", "a\u2028b\x0c\x85".encode()) + b"\n" + good)
        self.assertEqual(self.run_cli(path), expected([hit(0, browser=b) for b in "abc"], 3))

    def test_file_without_a_last_line_end(self):
        first, second = self.folder / "a.log", self.folder / "b.log"
        first.write_text(line(hit(0)))
        second.write_text(line(hit(10)) + "\n" + line(hit(20))[:-3])
        self.assertEqual(self.run_cli(first, second), expected([hit(0), hit(10)], 1, unreadable=1))

    def test_unfinished_gz_is_read_to_its_last_byte(self):
        rng = random.Random(3)
        hits = [hit(n, f"/{rng.randrange(10**9)}", ms=n % 90) for n in range(9000)]
        whole = self.file("a.gz", map(line, hits)).read_bytes()
        for share in (0.3, 0.71, 0.999):
            cut = self.folder / "cut.gz"
            cut.write_bytes(whole[:int(len(whole) * share)])
            text = b""
            with gzip.open(cut) as file:
                try:
                    while part := file.read1():
                        text += part
                except EOFError:
                    pass
            *_, last = text.split(b"\n")
            readable = re.search(rb'" \d+\.\d+$', last) is not None
            out = self.run_cli(cut, "--top", 0)
            self.assertEqual(out.splitlines()[0], f"requests        {text.count(b'\n') + readable}")
            self.assertEqual("unreadable lines  1" in out, bool(last) and not readable)

    def test_gz_plain_and_standard_input_together(self):
        hits = traffic(20, 300)
        packed = self.file("a.gz", map(line, hits[:100]))
        plain = self.file("b.log", map(line, hits[100:200]))
        out = self.run_cli(packed, "-", plain, stdin="\n".join(map(line, hits[200:])).encode())
        self.assertEqual(out, expected(hits[:100] + hits[200:] + hits[100:200], len(visit_starts(hits))))

    def test_missing_file_prints_nothing(self):
        good = self.file("a.log", [line(hit(0))])
        for args in ((good, self.folder / "none"), (good, self.folder / "none", "--by", "day")):
            self.assertEqual(self.run_cli(*args, code=2), "")
            self.assertTrue(self.err.strip())
            self.assertNotIn("Traceback", self.err)

    def test_no_requests(self):
        self.assertEqual(self.report([]), expected([], 0))
        self.assertEqual(self.report([hit(0)], "--site", "/x"), expected([], 0))

    def test_visit_over_midnight(self):
        hits = [hit(86_400 + 600), hit(86_400 - 600), hit(86_400 + 2300), hit(3 * 86_400), hit(3 * 86_400 - 1801)]
        out = self.report(hits, "--by", "day")
        self.assertEqual(out, expected_days(hits))
        self.assertEqual([text.split()[1] for text in out.splitlines() if text.startswith(("==", "visits "))],
                         ["2026-11-02", "1", "2026-11-03", "0", "2026-11-04", "1", "2026-11-05", "1"])

    def test_days_are_utc(self):
        hits = [hit(86_400 - 60, zone=2), hit(86_400 + 60, zone=-8)]
        self.assertEqual(self.report(hits, "--by", "day"), expected_days(hits))

    def test_by_day_with_site_top_and_unreadable_lines(self):
        hits = traffic(30, 300)
        lines = [*map(line, hits)]
        lines[5:5] = ["rubbish", "more"]
        shop = [h for h in hits if h["path"].startswith("/shop")]
        out = self.run_cli(self.file("a.log", lines), "--by", "day", "--top", 1, "--site", "/shop")
        self.assertEqual(out, expected_days(shop, 1, 2))
        self.assertEqual(self.run_cli(self.file("a.log", lines), "--top", 0, "--site", "/shop"),
                         expected(shop, len(visit_starts(shop)), 0, 2))

    def big(self, *args, stdin=False):
        path = self.folder / ("big.log" if stdin else "big.log.gz")
        rng = random.Random(4)
        with (open(path, "w") if stdin else gzip.open(path, "wt", compresslevel=1)) as file:
            for n in range(300_000):
                hour, rest = divmod(max(n + rng.randrange(-500, 500), 0), 3600)
                file.write(f'192.0.2.{n % 250} - - [{2 + hour // 24:02}/Nov/2026:{hour % 24:02}:{rest // 60:02}:{rest % 60:02} +0000] '
                           f'"GET /page/{n % 90}?visit={n} HTTP/1.1" 200 {n % 5000} "-" "Mozilla/5.0" {n % 900 / 1000:.3f}\n')
        with open(path if stdin else os.devnull, "rb") as given, open(self.folder / "out", "wb") as out:
            run = subprocess.run([sys.executable, "-c", MEASURE, "-" if stdin else str(path), *args], cwd=PROJECT, stdin=given,
                                 stdout=out, stderr=subprocess.PIPE, text=True)
        code, used = map(int, run.stderr.splitlines()[-1].split())
        self.assertEqual(code, 0, run.stderr[-500:])
        self.assertLess(used / 1024, 100)
        return (self.folder / "out").read_text()

    def test_memory(self):
        self.assertTrue(self.big(stdin=True).startswith("requests        300000\npage views      300000\nvisitors        250\nvisits          250\n"))

    def test_memory_by_day(self):
        self.assertEqual(self.big("--by", "day").count("visitors        250\n"), 4)


if __name__ == "__main__":
    unittest.main()
