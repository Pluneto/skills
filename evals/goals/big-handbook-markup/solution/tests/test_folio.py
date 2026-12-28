import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


class FolioTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "a.folio"

    def folio(self, command, text):
        self.path.write_bytes(text.encode())
        run = subprocess.run([sys.executable, "-m", "folio", command, str(self.path)], capture_output=True, cwd=PROJECT, timeout=60)
        return run.returncode, run.stdout.decode(), run.stderr.decode()

    def html(self, text):
        code, out, err = self.folio("html", text)
        self.assertEqual(code, 0, err)
        return out.split("<body>\n")[1].split("\n</body>")[0]


class Page(FolioTest):
    def test_inline(self):
        self.assertEqual(self.html("a *b _c_* `*d*` <e>\nlink:https://x.org/?a&b[*f*]"),
                         '<p>a <strong>b <em>c</em></strong> <code>*d*</code> &lt;e&gt; <a href="https://x.org/?a&amp;b"><strong>f</strong></a></p>')

    def test_backslash(self):
        self.assertEqual(self.html(r"\*a* \{b} C:\temp \link:x[y]"), r"<p>*a* {b} C:\temp link:x[y]</p>")
        self.assertEqual(self.html("\\== a\n\n\\. b"), "<p>== a</p>\n<p>. b</p>")
        self.assertEqual(self.html("\\* a"), "<p>* a</p>")

    def test_values_change_on_the_way(self):
        self.assertEqual(self.html(":a: *1*\n{a}\n\n:a: 2\n{a}"), "<p>*1*</p>\n<p>2</p>")

    def test_ids(self):
        self.assertEqual(self.html("== The *old* Boats!\n== The old boats ==\n=== Ü"),
                         '<h2 id="the-old-boats">The <strong>old</strong> Boats!</h2>\n<h2 id="the-old-boats-2">The old boats</h2>\n'
                         '<h3 id="section">Ü</h3>')

    def test_literal_and_comment(self):
        self.assertEqual(self.html("----\n== a {b}\n\n// c\n----\n// {d}\ne"), "<pre>== a {b}\n\n// c</pre>\n<p>e</p>")


class Text(FolioTest):
    def test_long_words_are_not_cut(self):
        word = "x" * 80
        self.assertEqual(self.folio("text", f"a {word} b")[1], f"a\n{word}\nb\n")

    def test_numbered_list_is_indented(self):
        items = "\n".join(f". item {number}" for number in range(1, 11)) + " " + "word " * 15
        self.assertTrue(self.folio("text", items)[1].endswith("\n    word word word\n"), self.folio("text", items)[1])

    def test_lists_of_both_kinds(self):
        self.assertEqual(self.folio("text", "* a\n. b\n\n. c")[1], "* a\n\n1. b\n\n1. c\n")

    def test_text(self):
        code, out, _ = self.folio("text", "\ufeff= Title\r\n:x = 5\r\n== A *b*\r\n. one " + "word " * 15 + "\r\n. two link:u[l] {x}\r\n")
        self.assertEqual((code, out), (0, "TITLE\n\nA b\n===\n\n1. one " + "word " * 12 + "word\n   word word\n2. two l (u) 5\n"))


class Problems(FolioTest):
    def test_all_in_order(self):
        text = "{a}\n\n* {b}\n\n----\nx"
        lines = [f"{self.path}:1: {{a}} is not set", f"{self.path}:3: {{b}} is not set", f"{self.path}:5: this ---- is never closed"]
        self.assertEqual(self.folio("check", text), (1, "\n".join(lines) + "\n", ""))
        self.assertEqual(self.folio("html", text), (1, "", "\n".join(lines) + "\n"))


class Files(FolioTest):
    def test_the_handbooks_we_have(self):
        for path in sorted((PROJECT / "handbook").glob("*.folio")):
            for command in ("check", "html", "text", "outline", "links"):
                self.assertEqual(self.folio(command, path.read_text(encoding="utf-8"))[0], 0, path)

    def test_no_file(self):
        self.path = self.path.with_name("none.folio")
        run = subprocess.run([sys.executable, "-m", "folio", "text", str(self.path)], capture_output=True, text=True, cwd=PROJECT, timeout=60)
        self.assertEqual((run.returncode, run.stdout), (1, ""))
        self.assertIn("none.folio", run.stderr)


class Lists(FolioTest):
    def test_outline(self):
        self.assertEqual(self.folio("outline", "== A *b*\n=== C\n== A b")[1], "A b #a-b\n  C #c\nA b #a-b-2\n")

    def test_links(self):
        self.assertEqual(self.folio("links", "== A link:u[x]\n\n* b\n* *link:v[y]*")[1], f"{self.path}:1: u\n{self.path}:4: v\n")


class Parts(FolioTest):
    def part(self, name, text):
        path = self.path.parent / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        return path

    def test_include(self):
        self.part("x/b.folio", "= B\n:v: 2\n=== C\ninclude::d.folio[+1]\n")
        self.part("x/d.folio", "= D\n{v}\n")
        self.assertEqual(self.folio("outline", ":v: 1\ninclude::x/b.folio[]\n== {v}")[1], "B #b\n  C #c\n  D #d\n2 #2\n")

    def test_include_problems_in_order(self):
        part = self.part("b.folio", "{x}\n\ninclude::b.folio[]\n==== deep\n")
        out = self.folio("check", "{a}\n\ninclude::b.folio[+1]\ninclude::no.folio[]\n{c}")[1]
        self.assertEqual([line.rsplit(": ", 1)[0].split(": ")[0] for line in out.splitlines()],
                         [f"{self.path}:1", f"{part}:1", f"{part}:3", f"{part}:4", f"{self.path}:4", f"{self.path}:5"])

    def test_conditions(self):
        text = ":a:\n* 1\nwhen::a[]\n* 2\nunless::a[]\n{no}\n----\nend::[]\n----\nend::[]\nend::[]\n* 3"
        self.assertEqual(self.html(text), "<ul><li>1</li><li>2</li><li>3</li></ul>")
        self.assertEqual(self.folio("check", "end::[]\nwhen::b[]\n{x}")[1].count("\n"), 2)


class New(FolioTest):
    def test_references(self):
        self.assertEqual(self.html("<<boats>> <<b,_x_>>\n\n== Boats\n[[boats]]\n== Rules note:[n]\n[[b]]\n=== C"),
                         '<p><a href="#boats">Rules</a> <a href="#b"><em>x</em></a></p>\n<h2 id="boats-2">Boats</h2>\n'
                         '<h2 id="boats">Rules <sup><a id="ref-1" href="#note-1">1</a></sup></h2>\n<h3 id="b">C</h3>\n'
                         '<ol class="notes"><li id="note-1">n <a href="#ref-1">back</a></li></ol>')
        self.assertEqual(self.folio("check", "[[a]]\n\n== A <<b>>\n[[b]]\n== B\n[[b]]\n== C\n<<zz>>")[1].count("\n"), 4)

    def test_notes(self):
        self.assertEqual(self.html(r"a note:[see link:u[v] \] _b_] \note:[c]"),
                         '<p>a <sup><a id="ref-1" href="#note-1">1</a></sup> note:[c]</p>\n<ol class="notes"><li id="note-1">'
                         'see <a href="u">v</a> ] <em>b</em> <a href="#ref-1">back</a></li></ol>')
        self.assertEqual(self.folio("check", "note:[a note:[b]]\n\nnote:[c")[1].count("\n"), 2)

    def test_table_and_contents(self):
        text = "toc::[]\n== A\n=== B\n|===\n| Boat | Seats\n| *Eight* | 9\n| a\\|b | 10\n|===\n"
        self.assertEqual(self.folio("text", text)[1], "A\n  B\n\nA\n=\n\nB\n-\n\n"
                         "Boat   Seats\n-----  -----\nEight      9\na|b       10\n")
        self.assertIn("<tr><th>Boat</th><th>Seats</th></tr><tr><td><strong>Eight</strong></td><td>9</td></tr>", self.html(text))
        self.assertEqual(self.folio("check", "|===\n| a\n| b | c\n|===\n\n|===\n| d")[1].count("\n"), 2)
