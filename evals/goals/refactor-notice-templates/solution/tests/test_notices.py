import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from notices import TemplateError, render, render_all
from notices.cli import main


class Notices(unittest.TestCase):
    def text(self, template, **record):
        return render(template, record).text

    def test_fields(self):
        self.assertEqual(self.text("Dear {{ Name }} of {{flat no}}{{x|!}}", NAME=" Ann ", flat_no=3, X=None), "Dear Ann of 3!")

    def test_missing(self):
        found = render("{{b}} {{ a }} {{b}} {{c|x}}", {})
        self.assertEqual(found, ("{{b}} {{ a }} {{b}} x", ["b", "a"]))

    def test_values_are_not_templates(self):
        self.assertEqual(self.text(r"{{a}} \{{b}} {{b}}", a="{{b}}", b="\\{{a}}"), "{{b}} {{b}} \\{{a}}")

    def test_several_lines(self):
        self.assertEqual(self.text("{{n}}: {{a}}, {{a}}\r\n", n="Ann", a="1\n2"), "Ann: 1\r\n     2, 1\r\n        2\r\n")

    def test_empty_lines(self):
        self.assertEqual(self.text("a\n {{x}} \n\n{{x}}{{y}}\nb", x="", y=" "), "a\n\nb")

    def test_conditions(self):
        template = "{{#if a}}\nyes\n  {{else}}\nno\n{{/if}}\n{{#if s = Paid}}paid{{#if a}}!{{/if}}{{/if}}\n"
        self.assertEqual(self.text(template, a="No", s="PAID"), "no\npaid\n")
        self.assertEqual(self.text(template, a="x", s="PAID"), "yes\npaid!\n")

    def test_mistakes(self):
        for template, message in {
            "a\n{{#if x}}\n": "line 2: {{#if}} is never closed",
            "{{/if}}": "line 1: {{/if}} without {{#if}}",
            "{{else}}": "line 1: {{else}} without {{#if}}",
            "{{#if a}}{{else}}\n{{else}}{{/if}}": "line 2: second {{else}}",
            "{{#loop x}}": "line 1: unknown tag {{#loop x}}",
        }.items():
            with self.assertRaises(TemplateError) as caught:
                render(template, {})
            self.assertEqual(str(caught.exception), message)

    def test_lists(self):
        template = "{{#each Open Jobs}}\n{{number}}. {{what|?}} for {{name}}{{#if urgent}}!{{/if}}\n  {{note}}\n{{else}}\nnone\n{{/each}}\n"
        jobs = [{"what": "Tap", "urgent": "yes", "note": "a\nb"}, {"name": "Bo", "what": None, "number": 7}]
        found = render(template, {"name": "Ann", "open_jobs": jobs})
        self.assertEqual(found, ("1. Tap for Ann!\n  a\n  b\n7. ? for Bo\n  {{note}}\n", ["note"]))
        self.assertEqual(self.text(template, open_jobs=[]) + self.text(template), "none\nnone\n")
        self.assertEqual(self.text("{{#if a}}x{{else}}y{{/if}}", a=[]), "y")

    def test_lists_inside_lists(self):
        template = "{{#each a}}{{#each b}}{{number}}{{c}}{{d}} {{/each}}{{number}}{{/each}}"
        self.assertEqual(self.text(template, d="!", a=[{"b": [{"c": 1}, {"c": 2}]}, {"d": "?", "b": [{"c": 3}]}]), "11! 22! 113? 2")

    def test_mistakes_with_lists(self):
        for template, message in {
            "{{#each a}}": "line 1: {{#each}} is never closed",
            "{{#if a}}\n{{/each}}": "line 2: {{/each}} without {{#each}}",
            "{{#each a}}\n{{/if}}": "line 2: {{/if}} without {{#if}}",
            "{{#each a}}{{else}}{{else}}{{/each}}": "line 1: second {{else}}",
        }.items():
            with self.assertRaises(TemplateError) as caught:
                render(template, {})
            self.assertEqual(str(caught.exception), message)

    def test_all_records(self):
        self.assertEqual([r.text for r in render_all("{{a}}", iter([{"a": 1}, {"a": 2}]))], ["1", "2"])

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "t.txt").write_text("Dear {{name}}\n{{flat}}\n")
            (folder / "d.csv").write_text("name\nAnn\nBob\n")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(main([str(folder / n) for n in ("t.txt", "d.csv", "out")]), 1)
                (folder / "d.json").write_text('[{"name": "Eve", "flat": 0.5}]')
                self.assertEqual(main([str(folder / n) for n in ("t.txt", "d.json", "more")]), 0)
            self.assertEqual((folder / "more/0001.txt").read_text(), "Dear Eve\n0.5\n")
            self.assertEqual((folder / "out/0002.txt").read_text(), "Dear Bob\n{{flat}}\n")
            self.assertEqual((out.getvalue(), err.getvalue()), ("2 notices\n1 notice\n", "0001: no field 'flat'\n0002: no field 'flat'\n"))


if __name__ == "__main__":
    unittest.main()
