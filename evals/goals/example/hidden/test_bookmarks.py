import html
import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.href = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.links.append([self.href, ""])

    def handle_data(self, data):
        if self.href is not None:
            self.links[-1][1] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.href = None


class Bookmarks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.db = self.folder / "db.json"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(PROJECT / "bookmarks.py"), *args], capture_output=True, text=True,
                              cwd=self.folder, env={**os.environ, "BOOKMARKS_DB": str(self.db)}, timeout=30)

    def store(self, *items):
        self.db.write_text(json.dumps(items))

    def found(self, *words):
        run = self.cli("search", *words)
        self.assertEqual(run.returncode, 0, run.stderr)
        return [line for line in run.stdout.splitlines() if "http" in line]

    def test_search_all_fields_any_case(self):
        self.store({"url": "http://a.test/python", "title": "A", "note": ""},
                   {"url": "http://b.test", "title": "PYTHON", "note": ""},
                   {"url": "http://c.test", "title": "C", "note": "about Python"},
                   {"url": "http://d.test", "title": "D", "note": "none"})
        self.assertEqual(len(self.found("python")), 3)

    def test_search_needs_every_word(self):
        self.store({"url": "http://a.test", "title": "red fish", "note": ""},
                   {"url": "http://b.test", "title": "red", "note": "fish"},
                   {"url": "http://c.test", "title": "red", "note": ""})
        self.assertEqual(len(self.found("red", "fish")), 2)

    def test_title_match_first(self):
        self.store({"url": "http://a.test", "title": "Other", "note": "tea"},
                   {"url": "http://b.test", "title": "Tea", "note": ""})
        self.assertIn("http://b.test", self.found("tea")[0])

    def test_search_format_matches_list(self):
        self.store({"url": "http://a.test", "title": "Tea", "note": "x"})
        self.assertEqual(self.found("tea"), self.cli("list").stdout.splitlines())

    def test_search_old_file_without_notes(self):
        self.store({"url": "http://a.test", "title": "Tea"}, {"url": "http://b.test", "title": "Coffee"})
        self.assertEqual(len(self.found("coffee")), 1)

    def test_search_keeps_file(self):
        self.store({"url": "http://a.test", "title": "Tea"})
        before = self.db.read_bytes()
        self.found("tea")
        self.assertEqual(self.db.read_bytes(), before)

    def exported(self, *items):
        self.store(*items)
        run = self.cli("export", "out.html")
        self.assertEqual(run.returncode, 0, run.stderr)
        return (self.folder / "out.html").read_text(encoding="utf-8")

    def test_export_format(self):
        text = self.exported({"url": "http://a.test", "title": "Tea", "note": ""})
        self.assertTrue(text.lstrip().upper().startswith("<!DOCTYPE NETSCAPE-BOOKMARK-FILE-1>"))
        self.assertRegex(text.upper(), r"<DL>")

    def test_export_escapes(self):
        url, title = 'http://a.test/?a=1&b="2"', "Salt & <Pepper>"
        parser = Links()
        parser.feed(self.exported({"url": url, "title": title, "note": "a < b"}))
        self.assertEqual([[h, html.unescape(t)] for h, t in parser.links], [[url, title]])

    def test_export_unicode_and_old_records(self):
        text = self.exported({"url": "http://a.test", "title": "Café ☕"}, {"url": "http://b.test", "title": "B"})
        parser = Links()
        parser.feed(text)
        self.assertEqual(len(parser.links), 2)
        self.assertIn("Café ☕", html.unescape(text))

    def test_export_nothing(self):
        self.assertEqual(self.cli("export", "out.html").returncode, 0)
        self.assertTrue((self.folder / "out.html").exists())

    def test_existing_commands_still_work(self):
        self.assertEqual(self.cli("add", "http://a.test", "Tea", "--note", "x").returncode, 0)
        self.assertEqual(self.cli("list").stdout.strip(), "Tea  http://a.test")
