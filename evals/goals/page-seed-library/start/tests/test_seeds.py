import csv
import io
import tempfile
import unittest
from pathlib import Path

from seeds.site import respond

HEAD = "id,name,type,sow,packets,added,notes\n"
ROWS = """1,Broad bean,bean,Oct-Feb,12,2025-01-11,Hardy
2,Runner bean,bean,May-Jun,0,2024-03-02,<b>tall</b>
3,Tomato,tomato,Feb-Apr,31,2025-02-08,Sweet & small
4,Énorme,squash,Apr-May,,,=1+1
"""


class SeedsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "seeds.csv"
        self.path.write_text(HEAD + ROWS, encoding="utf-8")

    def get(self, target, status=200):
        reply = respond(target, self.path)
        self.assertEqual(reply[0], status)
        return reply[2]


class Listing(SeedsTest):
    def test_all_sorted_without_accents(self):
        text = self.get("/")
        places = [text.index(n) for n in ("Broad bean (", "Énorme (", "Runner bean (", "Tomato (")]
        self.assertEqual(places, sorted(places))

    def test_search_ignores_accents(self):
        text = self.get("/?q=enorme")
        self.assertIn("Énorme", text)
        self.assertNotIn("Tomato (box 3)", text)

    def test_printed_links(self):
        for old in ("bean", "beans", "BEAN"):
            text = self.get(f"/?type={old}")
            self.assertIn("Runner bean", text)
            self.assertNotIn("Tomato (box 3)", text)

    def test_junk_is_ignored(self):
        self.assertIn("Tomato", self.get("/?type=zzz&utm=1"))

    def test_nothing_found(self):
        self.assertIn("No seeds found", self.get("/?q=%3Cb%3Exyz"))

    def test_only_types_in_file(self):
        self.assertIn("Only Beans", self.get("/?type=bean"))


class Detail(SeedsTest):
    def test_escaped(self):
        self.assertIn("&lt;b&gt;tall", self.get("/seed/2"))

    def test_way_back(self):
        self.assertIn('href="/?q=tall&amp;type=bean"', self.get("/seed/2?from=q%3Dtall%26type%3Dbean"))

    def test_unknown(self):
        self.get("/seed/99", 404)


class Download(SeedsTest):
    def test_same_list_and_safe_cells(self):
        rows = list(csv.DictReader(io.StringIO(self.get("/seeds.csv?q=enorme"))))
        self.assertEqual([(r["name"], r["notes"]) for r in rows], [("Énorme", "'=1+1")])
