import contextlib
import gzip
import io
import itertools
import tempfile
import unittest
from pathlib import Path

from accessreport.cli import main
from accessreport.visits import Visits


def line(time, path="/", address="192.0.2.1", status=200, size=100, browser="Mozilla/5.0", seconds="0.010", method="GET"):
    return f'{address} - - [03/Nov/2026:{time} +0000] "{method} {path} HTTP/1.1" {status} {size} "-" "{browser}" {seconds}'


class Report(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def file(self, name, *lines):
        path = self.folder / name
        path.write_bytes("".join(f"{text}\n" for text in lines).encode())
        return str(path)

    def run_cli(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(list(args)), code)
        return out.getvalue()

    def number(self, name, *args):
        return next(text.split()[-1] for text in self.run_cli(*args).splitlines() if text.startswith(name))

    def test_report(self):
        path = self.file("a.log", line("10:00:00"), line("10:10:00", "/news/?id=1", seconds="0.030"), "rubbish",
                         line("10:20:00", "/news", status=500, size="-", seconds="0.020"), line("11:00:00", "/news"))
        self.assertEqual(self.run_cli(path), "requests        4\npage views      3\nvisitors        1\nvisits          2\n"
                                             "bytes           300\nmedian time     10 ms\nslowest 5%      30 ms\nerrors          25.0%\n"
                                             "unreadable lines  1\n\ntop pages\n     2  /news\n     1  /\n")

    def test_visits_across_files_in_any_order(self):
        new = self.file("new.log", line("10:30:00"))
        old = self.file("old.log", line("10:00:00"), line("11:00:00"), line("11:30:01"))
        self.assertEqual(self.number("visits ", new, old), "2")

    def test_robots_and_other_requests(self):
        path = self.file("a.log", line("10:00:00", browser="GoogleBot"), line("10:00:00", method="POST"), line("10:00:00", status=404))
        self.assertEqual(self.number("requests", path), "3")
        self.assertEqual(self.number("page views", path), "0")

    def test_site_and_top(self):
        path = self.file("a.log", line("10:00:00", "/a"), line("10:00:00", "/b/1"), line("10:00:00", "/b/2"))
        self.assertTrue(self.run_cli(path, "--site", "/b", "--top", "1").endswith("top pages\n     1  /b/1\n"))
        self.assertNotIn("top pages", self.run_cli(path, "--top", "0"))

    def test_gz_that_ends_in_the_middle(self):
        data = gzip.compress("\n".join(line("10:00:00", f"/{n}", size=n * 7919) for n in range(3000)).encode())
        path = self.folder / "a.gz"
        path.write_bytes(data[:len(data) // 2])
        self.assertGreater(int(self.number("requests", str(path))), 100)

    def test_by_day(self):
        late = line("23:50:00", "/late")
        early = [text.replace("03/Nov", "04/Nov") for text in (line("00:10:00"), line("12:00:00", address="192.0.2.2"))]
        local = line("00:30:00").replace("03/Nov", "05/Nov").replace("+0000", "+0100")
        path = self.file("a.log", *early, local, "rubbish", late)
        out = self.run_cli(path, "--by", "day")
        first, second = out.split("== 2026-11-04 ==")
        self.assertTrue(first.startswith("== 2026-11-03 ==\nrequests        1\n"))
        self.assertTrue(first.endswith("top pages\n     1  /late\n\n"))
        self.assertIn("visits          1\n", first)
        self.assertIn("requests        3\npage views      3\nvisitors        2\nvisits          2\n", second)
        self.assertTrue(second.endswith("     3  /\n\nunreadable lines  1\n"))
        self.assertEqual(out.count("unreadable"), 1)

    def test_visits_do_not_depend_on_the_order(self):
        times = [0, 1800, 3601, 5000, 6800, 9000, 10801]
        for order in itertools.permutations(times):
            visits = Visits()
            for time in order:
                visits.add(time)
            self.assertEqual((list(visits.starts), list(visits.ends)), ([0, 3601, 9000, 10801], [1800, 6800, 9000, 10801]))

    def test_missing_file(self):
        self.assertEqual(self.run_cli(self.file("a.log", line("10:00:00")), str(self.folder / "none"), code=2), "")

    def test_nothing(self):
        self.assertIn("median time     0 ms\nslowest 5%      0 ms\nerrors          0.0%\n", self.run_cli(self.file("a.log")))


if __name__ == "__main__":
    unittest.main()
