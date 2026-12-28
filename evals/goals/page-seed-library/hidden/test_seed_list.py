import csv
import io
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from seeds.site import respond


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
CLOSES_ITSELF = {"li", "option", "tr", "td", "th", "p", "dt", "dd"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.parts = tag, attrs, parent, []

    def all(self, *tags):
        for part in self.parts:
            if isinstance(part, Node):
                if not tags or part.tag in tags:
                    yield part
                yield from part.all(*tags)

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        return " ".join("".join(p if isinstance(p, str) else f" {p.text()} " for p in self.parts).split())

    def inside(self, tag):
        node = self.parent
        while node and node.tag != tag:
            node = node.parent
        return node


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.source = text
        self.root = self.at = Node("root", {}, None)
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in CLOSES_ITSELF and self.at.tag == tag:
            self.at = self.at.parent
        node = Node(tag, {k: v if v is not None else "" for k, v in attrs}, self.at)
        self.at.parts.append(node)
        if tag not in VOID:
            self.at = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        node = self.at
        while node.parent and node.tag != tag:
            node = node.parent
        if node.parent:
            self.at = node.parent

    def handle_data(self, data):
        self.at.parts.append(data)

    def all(self, *tags):
        return list(self.root.all(*tags))

    def text(self):
        body = self.all("body")
        return (body[0] if body else self.root).text()

    def title(self):
        return self.all("title")[0].text()

    def by_id(self, name):
        return next((n for n in self.all() if n.attrs.get("id") == name), None)

    def control(self, name):
        return next((n for n in self.all("input", "select", "textarea") if n.attrs.get("name") == name), None)

    def label(self, control):
        for node in self.all("label"):
            if control.attrs.get("id") and node.attrs.get("for") == control.attrs["id"]:
                return node.text()
        around = control.inside("label")
        return around.text() if around else ""


def fields(form):
    found = []
    for node in form.all("input", "select", "textarea"):
        name, kind = node.attrs.get("name"), node.attrs.get("type", "text").lower()
        if not name or "disabled" in node.attrs or kind in ("submit", "button", "image", "reset", "file"):
            continue
        if node.tag == "select":
            options = list(node.all("option"))
            chosen = [o for o in options if "selected" in o.attrs] or ([] if "multiple" in node.attrs else options[:1])
            found += [(name, o.attrs.get("value", o.text())) for o in chosen]
        elif node.tag == "textarea":
            found.append((name, "".join(p for p in node.parts if isinstance(p, str)).removeprefix("\n")))
        elif kind not in ("checkbox", "radio") or "checked" in node.attrs:
            found.append((name, node.attrs.get("value", "on" if kind in ("checkbox", "radio") else "")))
    return found


def button(form, words=""):
    found = [n for n in form.all("button", "input")
             if (n.tag == "button" and n.attrs.get("type", "submit") == "submit") or n.attrs.get("type") == "submit"]
    found = [n for n in found if words.lower() in (n.text() or n.attrs.get("value", "")).lower()]
    return [(n.attrs["name"], n.attrs.get("value", "")) for n in found[:1] if n.attrs.get("name")]


HEAD = "id,name,type,sow,packets,added,notes\n"
SMALL = HEAD + """1,Broad bean,bean,Oct-Feb,12,2025-01-11,Hardy
2,Runner bean,bean,May-Jun,0,2024-03-02,climbs
3,Tomato,tomato,"Feb-Mar, Sep",31,2025-02-08,Sweet & small
4,Énorme,squash,Apr-May,,,climbs
5,Fern,flower,,12,2025-02-08,
6,Dill,herb,Apr,3,,climbs
"""


def state(address):
    params = parse_qs(urlsplit(address).query)
    return {"q": params.get("q", [""])[0], "type": sorted(params.get("type", [])), "month": params.get("month", [""])[0],
            "stock": params.get("stock", [""])[0], "sort": params.get("sort", ["name"])[0],
            "page": params.get("page", ["1"])[0]}


def many(count):
    return HEAD + "".join(f"{n},Pea {n:02},{'bean' if n % 2 else 'leaf'},Apr,{n},2025-01-01,row\n" for n in range(1, count + 1))


class Seeds(unittest.TestCase):
    text = SMALL

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "seeds.csv"
        self.path.write_text(self.text, encoding="utf-8")

    def get(self, target):
        status, _, text = respond(target, self.path)
        self.assertEqual(status, 200, target)
        return Page(text)

    def links(self, page, words=""):
        return [(a.text(), urljoin("/", a.attrs["href"])) for a in page.all("a")
                if "href" in a.attrs and words.lower() in a.text().lower()]

    def boxes(self, target):
        return [int(urlsplit(href).path[6:]) for _, href in self.links(self.get(target)) if href.startswith("/seed/")]

    def form(self, page):
        control = page.control("q")
        return "/?" + urlencode(fields(control.inside("form")))


class Filters(Seeds):
    def test_several_types(self):
        self.assertEqual(self.boxes("/?type=bean&type=squash"), [1, 4, 2])

    def test_month_in_ranges_over_new_year_and_lists(self):
        for month, boxes in (("1", [1]), ("2", [1, 3]), ("3", [3]), ("9", [3]), ("12", [1]), ("5", [4, 2]), ("8", [])):
            self.assertEqual(self.boxes(f"/?month={month}"), boxes, month)

    def test_stock_counts_uncounted_seeds_as_there(self):
        self.assertEqual(self.boxes("/?stock=1"), [1, 6, 4, 5, 3])

    def test_filters_combine_with_search(self):
        self.assertEqual(self.boxes("/?q=CLIMBS&month=5&stock=1&type=bean&type=squash"), [4])

    def test_printed_old_type_names_still_work(self):
        page = self.get("/?type=beans&type=tomatos")
        self.assertEqual(self.boxes("/?type=beans&type=tomatos"), [1, 2, 3])
        self.assertEqual(state(self.form(page))["type"], ["bean", "tomato"])

    def test_junk_values_are_ignored(self):
        for junk in ("month=13", "month=0", "month=May", "sort=price", "stock=perhaps", "type=zzz", "page=x", "page=-3",
                     "page=0", "month=%C2%B2", "utm=1"):
            self.assertEqual(self.boxes("/?" + junk), [1, 6, 4, 5, 2, 3], junk)

    def test_unknown_type_beside_a_known_one(self):
        self.assertEqual(self.boxes("/?type=zzz&type=herb"), [6])


class Sorting(Seeds):
    def test_new_first_unknown_day_last_ties_by_name(self):
        self.assertEqual(self.boxes("/?sort=new"), [5, 3, 1, 2, 6, 4])

    def test_most_packets_first_uncounted_last(self):
        self.assertEqual(self.boxes("/?sort=packets"), [3, 1, 5, 6, 2, 4])


class ActiveFilters(Seeds):
    def test_each_link_takes_away_exactly_one(self):
        here = "/?" + urlencode([("q", 'a & "b"'), ("type", "bean"), ("type", "squash"), ("month", "5"), ("stock", "1"), ("sort", "new")])
        page, now = self.get(here), state(here)
        found = [state(href) for _, href in self.links(page) if urlsplit(href).path == "/"]
        for change in ({"q": ""}, {"type": ["squash"]}, {"type": ["bean"]}, {"month": ""}, {"stock": ""}):
            self.assertIn({**now, **change}, found, change)

    def test_same_link_text_goes_to_the_same_place(self):
        seen = {}
        page = self.get("/?q=b&type=bean&type=squash&month=5&stock=1")
        for text, href in self.links(page):
            self.assertTrue(any(c.isalpha() for c in text), text)
            self.assertEqual(seen.setdefault(text, href), href, text)

    def test_removing_a_filter_starts_on_page_one(self):
        self.path.write_text(many(90), encoding="utf-8")
        page = self.get("/?q=pea&type=bean&page=2")
        found = [state(href) for _, href in self.links(page) if urlsplit(href).path == "/"]
        self.assertIn({**state("/?type=bean"), "page": "1"}, found)


class Pages(Seeds):
    text = many(57)

    def test_twenty_per_page_with_range(self):
        self.assertEqual(self.boxes("/"), list(range(1, 21)))
        self.assertEqual(self.boxes("/?page=2"), list(range(21, 41)))
        self.assertIn("21 to 40 of 57", self.get("/?page=2").text())
        self.assertIn("41 to 57 of 57", self.get("/?page=3").text())

    def test_page_past_the_end_shows_the_last(self):
        for number in ("4", "9999999999999"):
            self.assertEqual(self.boxes(f"/?page={number}"), list(range(41, 58)))
        self.assertIn("Previous page", self.get("/?page=99").text())
        self.assertEqual(state(self.links(self.get("/?page=99"), "Previous page")[0][1])["page"], "2")

    def test_no_dead_page_links(self):
        self.assertEqual(self.links(self.get("/"), "Previous page"), [])
        self.assertEqual(self.links(self.get("/?page=3"), "Next page"), [])
        self.path.write_text(many(20), encoding="utf-8")
        self.assertEqual(self.links(self.get("/"), "Next page"), [])

    def test_turning_the_page_keeps_everything(self):
        here = "/?q=pea+row&type=bean&type=leaf&month=4&stock=1&sort=packets&page=2"
        page = self.get(here)
        for words, number in (("Previous page", "1"), ("Next page", "3")):
            self.assertEqual(state(self.links(page, words)[0][1]), {**state(here), "page": number})

    def test_form_keeps_everything_but_the_page(self):
        here = "/?q=pea+row&type=bean&type=leaf&month=4&stock=1&sort=packets&page=2"
        self.assertEqual(state(self.form(self.get(here))), {**state(here), "page": "1"})

    def test_way_back_from_a_seed(self):
        here = "/?q=pea+row&type=bean&type=leaf&month=4&stock=1&sort=packets&page=2"
        page = self.get(here)
        seed = next(href for _, href in self.links(page) if href.startswith("/seed/"))
        back = self.links(self.get(seed), "Back to the list")[0][1]
        self.assertEqual((urlsplit(back).path, state(back)), ("/", state(here)))

    def test_download_has_all_pages_in_order(self):
        page = self.get("/?type=bean&sort=packets&page=2")
        status, kind, text = respond(self.links(page, "Download this list")[0][1], self.path)
        self.assertEqual((status, kind.split(";")[0]), (200, "text/csv"))
        self.assertEqual([int(r["id"]) for r in csv.DictReader(io.StringIO(text))], list(range(57, 0, -2)))


class Nothing(Seeds):
    def test_empty_result(self):
        here = "/?q=%3Cb%3Ezzz&type=bean&month=5"
        page = self.get(here)
        self.assertEqual(self.boxes(here), [])
        self.assertEqual(page.all("b"), [])
        self.assertEqual(state(self.form(page)), state(here))
        self.assertTrue([href for _, href in self.links(page) if href == "/"])


class Form(Seeds):
    def test_every_field_has_a_visible_label(self):
        page = self.get("/")
        shown = [n for n in page.control("q").inside("form").all("input", "select") if n.attrs.get("type") not in ("hidden", "submit")]
        self.assertTrue({"q", "type", "month", "stock"} <= {n.attrs.get("name") for n in shown})
        for node in shown:
            self.assertTrue(page.label(node), node.attrs)
