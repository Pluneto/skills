import csv
import io
import tempfile
import unittest
from pathlib import Path

from seeds.catalog import sow_months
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

    def names(self, query):
        return [r["name"] for r in csv.DictReader(io.StringIO(self.get("/seeds.csv?" + query)))]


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
        self.assertIn("Remove filter: Beans", self.get("/?type=bean"))

    def test_filters_together(self):
        self.assertEqual(self.names("type=beans&type=squash&stock=1"), ["Broad bean", "Énorme"])
        self.assertEqual(self.names("month=1&type=bean"), ["Broad bean"])
        self.assertEqual(self.names("month=4&stock=1&q=enorme"), ["Énorme"])

    def test_sorting(self):
        self.assertEqual(self.names("sort=new"), ["Tomato", "Broad bean", "Runner bean", "Énorme"])
        self.assertEqual(self.names("sort=packets"), ["Tomato", "Broad bean", "Runner bean", "Énorme"])

    def test_remove_one_filter(self):
        text = self.get("/?q=a&type=bean&type=tomato&month=5&stock=1&sort=new&page=2")
        self.assertIn('href="/?q=a&amp;type=tomato&amp;month=5&amp;stock=1&amp;sort=new"', text)
        self.assertIn('href="/?q=a&amp;type=bean&amp;type=tomato&amp;stock=1&amp;sort=new"', text)

    def test_junk_values(self):
        for query in ("month=13", "month=x", "page=-1", "page=" + "9" * 5000, "sort=zzz", "stock=maybe"):
            self.assertEqual(len(self.names(query)), 4, query[:20])


class Months(unittest.TestCase):
    def test_months(self):
        for text, months in (("Apr", {4}), ("Oct-Feb", {10, 11, 12, 1, 2}), ("Mar-Apr, Sep", {3, 4, 9}), ("", set()),
                             ("when warm", set())):
            self.assertEqual(sow_months(text), months)


class Pages(SeedsTest):
    def setUp(self):
        super().setUp()
        self.path.write_text(HEAD + "".join(f"{n},Pea {n:02},bean,Apr,1,,\n" for n in range(1, 46)), encoding="utf-8")

    def test_pages(self):
        text = self.get("/?type=bean&page=2")
        self.assertIn("21 to 40 of 45", text)
        self.assertIn('href="/?type=bean"', text)
        self.assertIn('href="/?type=bean&amp;page=3"', text)
        self.assertIn('href="/seed/21?from=type%3Dbean%26page%3D2"', text)
        self.assertIn("41 to 45 of 45", self.get("/?page=99"))

    def test_download_has_all(self):
        self.assertEqual(len(self.names("page=2")), 45)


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
