import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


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


class Folio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def part(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def run_folio(self, command, text, *more):
        self.part("main.folio", text)
        run = subprocess.run([sys.executable, "-m", "folio", command, str(self.folder / "main.folio"), *more], capture_output=True, cwd=PROJECT, timeout=60)
        self.err = run.stderr.decode("utf-8")
        self.assertNotIn("Traceback", self.err)
        return run.returncode, run.stdout.decode("utf-8")

    def out(self, command, text, *more):
        code, out = self.run_folio(command, text, *more)
        self.assertEqual(code, 0, self.err)
        return out

    def body(self, text, *more):
        return self.out("html", text, *more).split("<body>", 1)[1].split("</body>")[0].strip()

    def flat(self, made):
        return re.sub(r">\s*\n\s*<", "><", made)

    def assertBody(self, made, wanted, msg=None):
        self.assertEqual(self.flat(made), self.flat(wanted), msg)

    def page(self, text, *more):
        return Page(self.out("html", text, *more))

    def words(self, text, *more):
        return self.page(text, *more).text()

    def outline(self, text, *more):
        return self.out("outline", text, *more).splitlines()

    def places(self, text, *more, command="check"):
        code, out = self.run_folio(command, text, *more)
        self.assertEqual(code, 1, out)
        return [self.place(line) for line in (out if command == "check" else self.err).splitlines()]

    def place(self, line):
        path, number = line.split(": ", 1)[0].rsplit(":", 1)
        return f"{(self.folder / path).resolve().relative_to(self.folder.resolve())}:{number}"


class Parts(Folio):
    def test_part_stands_where_it_is_included(self):
        self.part("boats/rules.folio", "Two\n\ninclude::more/oars.folio[]\n")
        self.part("boats/more/oars.folio", "Three")
        self.assertBody(self.body("One\ninclude::boats/rules.folio[]\nFour"), "<p>One</p>\n<p>Two</p>\n<p>Three</p>\n<p>Four</p>")

    def test_values_go_on_counting(self):
        self.part("a.folio", "{x}\n\n:x: 2\n:y: 3\n")
        self.assertEqual(self.words(":x: 1\ninclude::a.folio[]\n{x} {y}"), "1 2 3")

    def test_title_becomes_a_section(self):
        self.part("a.folio", "// first\n= Rules\n=== Deep\n== Next\n")
        self.assertEqual(self.outline("= Book\ninclude::a.folio[]"), ["Rules #rules", "  Deep #deep", "Next #next"])

    def test_moving_down_adds_up(self):
        self.part("a.folio", "= A\ninclude::b.folio[+1]\n== C\n")
        self.part("b.folio", "= B\n")
        self.assertEqual(self.outline("include::a.folio[+1]\ninclude::b.folio[+2]\n== D"), ["  A #a", "    B #b", "  C #c", "    B #b-2", "D #d"])

    def test_too_deep(self):
        self.part("a.folio", "= A\n\n=== B\n==== C\n")
        self.assertEqual(self.places("include::a.folio[+1]"), ["a.folio:4"])

    def test_missing_file_and_circle(self):
        self.assertEqual(self.places("x\n\ninclude::none.folio[]\ninclude::main.folio[]"), ["main.folio:3", "main.folio:4"])
        self.part("a.folio", "include::b/c.folio[]")
        self.part("b/c.folio", "x\ninclude::../a.folio[]")
        self.assertEqual(self.run_folio("check", "include::a.folio[]")[0], 1)
        self.part("d.folio", "x")
        self.assertEqual(self.words("include::d.folio[]\ninclude::d.folio[]"), "x x")


class Conditions(Folio):
    def test_when_and_unless(self):
        text = "when::board[]\nA\nend::[]\nunless::board[]\nB\nend::[]\n:board:\nwhen::board[]\nC\nend::[]\nunless::board[]\nD\nend::[]"
        self.assertEqual(self.words(text), "B C")

    def test_nested(self):
        text = ":a:\nwhen::a[]\n1\n\nunless::b[]\n2\n\nwhen::b[]\n3\nend::[]\nend::[]\nend::[]\nwhen::b[]\nwhen::a[]\n4\nend::[]\n5\nend::[]\n6"
        self.assertEqual(self.words(text), "1 2 6")

    def test_lists_and_paragraphs_go_on(self):
        self.assertBody(self.body(":a:\n* 1\nwhen::a[]\n* 2\nend::[]\nunless::a[]\n* no\nend::[]\n* 3"), "<ul><li>1</li><li>2</li><li>3</li></ul>")
        self.assertBody(self.body(":a:\none\nwhen::a[]\ntwo\nend::[]\nthree"), "<p>one two three</p>")

    def test_left_out_lines_do_nothing(self):
        text = ":x: 1\nwhen::no[]\n:x: 2\n{unknown} <<nowhere>>\ninclude::none.folio[]\n[[a]]\n|===\nend::[]\n{x}"
        self.assertEqual(self.words(text), "1")

    def test_ends_have_to_match(self):
        self.assertEqual(self.places("a\nend::[]\nwhen::a[]\nunless::b[]\nend::[]\nb"), ["main.folio:2", "main.folio:3"])


class CommandLine(Folio):
    def test_set(self):
        self.assertEqual(self.words("{season}\nwhen::board[]\nboard\nend::[]", "--set", "season=2027 = new", "--set", "board"), "2027 = new board")
        self.part("a.folio", ":season: 2025\n{season}\n")
        self.assertEqual(self.words(":season: 2026\n{season}\n\n:season: 2024\ninclude::a.folio[]\n{season}", "--set", "season=2027"), "2027 2027 2027")

    def test_set_works_for_every_command(self):
        for command, wanted in (("outline", "2027 #2027\n"), ("text", "2027\n====\n"), ("check", ""), ("links", "")):
            self.assertEqual(self.out(command, "== {season}", "--set", "season=2027"), wanted, command)


class References(Folio):
    def test_given_id(self):
        page = self.page("See <<boat-rules>>.\n\n[[boat-rules]]\n== The rules")
        self.assertEqual([(a.attrs["href"], a.text()) for a in page.all("a")], [("#boat-rules", "The rules")])
        self.assertEqual(page.by_id("boat-rules").text(), "The rules")
        text = "Read <<rules,these rules>> and <<rules>>.\n\n== Rules"
        links = [(a.attrs["href"], a.text()) for a in self.page(text).all("a")]
        self.assertEqual(links, [("#rules", "these rules"), ("#rules", "Rules")])
        self.assertTrue(self.out("text", text).startswith("Read these rules and Rules.\n"))

    def test_wrong_ids_and_references(self):
        self.assertEqual(self.places("[[a]]\n\n== A\n[[b]]\n== B\n[[b]]\n== C\n[[c]]"), ["main.folio:1", "main.folio:6", "main.folio:8"])
        self.assertEqual(self.places("== A <<b>>\n[[b]]\n== B\n<<nowhere>>"), ["main.folio:1", "main.folio:4"])

    def test_made_ids_give_way(self):
        self.assertEqual(self.outline("== Boats\n[[boats]]\n== Rules\n== Boats"), ["Boats #boats-2", "Rules #boats", "Boats #boats-3"])


class Notes(Folio):
    def test_page(self):
        self.assertBody(self.body("Row note:[Ask the *coach*.] now.\n\nStop note:[Or not.]"),
                         '<p>Row <sup><a id="ref-1" href="#note-1">1</a></sup> now.</p>\n<p>Stop <sup><a id="ref-2" href="#note-2">2</a></sup></p>\n'
                         '<ol class="notes"><li id="note-1">Ask the <strong>coach</strong>. <a href="#ref-1">back</a></li>'
                         '<li id="note-2">Or not. <a href="#ref-2">back</a></li></ol>')

    def test_plain_text(self):
        long = "word " * 20
        self.assertEqual(self.out("text", f"Row note:[Ask the *coach*.] now.\n\nStop.note:[{long.strip()}]"),
                         f"Row [1] now.\n\nStop.[2]\n\nNotes\n=====\n\n[1] Ask the coach.\n[2] {('word ' * 13).strip()}\n    {('word ' * 7).strip()}\n")

    def test_brackets(self):
        page = self.page(r"a note:[see link:https://x.org[the list], [this] or \] so] b")
        self.assertEqual(page.by_id("note-1").text().removesuffix(" back"), "see the list , [this] or ] so")
        self.assertIn("https://x.org", [a.attrs["href"] for a in page.all("a")])
        self.assertEqual(self.places("a\n\nb note:[c note:[d]]"), ["main.folio:3"])


class Tables(Folio):
    TEXT = "|===\n| Boat | Seats | Shed\n| *Eight* | 9 | 2 \\| 3\n| Scull | 10 | 4\n|==="

    def test_page(self):
        self.assertBody(self.body(self.TEXT), "<table><tr><th>Boat</th><th>Seats</th><th>Shed</th></tr><tr><td><strong>Eight</strong></td><td>9</td>"
                                               "<td>2 | 3</td></tr><tr><td>Scull</td><td>10</td><td>4</td></tr></table>")

    def test_plain_text(self):
        self.assertEqual(self.out("text", self.TEXT), "Boat   Seats  Shed\n-----  -----  -----\nEight      9  2 | 3\nScull     10  4\n")
        long = "word " * 30
        self.assertIn(long.strip(), self.out("text", f"|===\n| A | B\n| {long} | x\n|==="))

    def test_problems(self):
        self.assertEqual(self.places("|===\n| a | b\n| c\n| d | e | f\n|===\n\n|===\n| g"), ["main.folio:3", "main.folio:4", "main.folio:7"])


class Contents(Folio):
    TEXT = "toc::[]\n\n== Boats\n=== Oars\n==== Blades\n== Rules\n"

    def test_page(self):
        self.assertIn('<ul class="toc"><li class="level-2"><a href="#boats">Boats</a></li><li class="level-3"><a href="#oars">Oars</a></li>'
                      '<li class="level-2"><a href="#rules">Rules</a></li></ul>', self.flat(self.body(self.TEXT)))

    def test_plain_text(self):
        self.assertTrue(self.out("text", self.TEXT).startswith("Boats\n  Oars\nRules\n\nBoats\n=====\n"))
