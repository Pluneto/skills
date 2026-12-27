import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from notices import render, render_all

SAME = "'The text may not change by a single character'"


class HardNotices(unittest.TestCase):
    def cli(self, template, name, data, code=0):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "t.txt").write_bytes(template.encode())
            (folder / name).write_text(data, encoding="utf-8")
            run = subprocess.run([sys.executable, "-m", "notices", folder / "t.txt", folder / name, folder / "out"], cwd=PROJECT,
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, code, f"{SAME}: {run.stderr[-400:]}")
            return [path.read_bytes().decode() for path in sorted((folder / "out").glob("*"))]

    def test_row_with_more_cells_than_columns(self):
        self.assertEqual(self.cli("Dear {{name}} of {{flat}}{{note}}\n", "d.csv", "name,flat,note\nAnn,3,\nBo,4,x,,\nCy,5\n"),
                         ["Dear Ann of 3\n", "Dear Bo of 4x\n", "Dear Cy of 5\n"], SAME)

    def test_every_kind_of_line_end_in_a_value(self):
        for end in ("\r", "\v", "\f", "\u2028", "\x85", "\r\n"):
            self.assertEqual(render("- {{a}}|\r\n{{#each b}}\r\n  * {{a}}\r\n{{/each}}\r\n", {"a": f"one{end}two", "b": [{"a": f"1{end}2"}]}).text,
                             "- one\r\n  two|\r\n  * 1\r\n    2\r\n",
                             f"'the second and later lines are moved to the right with spaces' and {SAME}: {end!r}")

    def test_deep_nesting(self):
        depth = 1500
        opened = "".join(("{{#if a}}\n", "{{#each b}}\n")[n % 2] for n in range(depth))
        closed = "".join(("{{/if}}\n", "{{/each}}\n")[n % 2] for n in reversed(range(depth)))
        found = render(f"{opened}{{{{a}}}} {{{{number}}}}\n{closed}end\n", {"a": "x", "b": [{}]})
        self.assertEqual(found, ("x 1\nend\n", []), "'`{{#each}}` and `{{#if}}` can stand inside each other at any depth'")

    def test_numbers_in_a_json_file_are_put_in_as_they_are(self):
        data = '[{"rent": 1250.50, "paid": 0, "jobs": [{"cost": 12.00}, {"cost": 1.10}]}]'
        self.assertEqual(self.cli("{{rent}}{{#if paid}} paid{{/if}}{{#each jobs}} {{number}}:{{cost}}{{/each}}", "d.json", data),
                         ["1250.50 1:12.00 2:1.10"], "'A value is put in as it is.'")

    def test_names_in_an_item_follow_the_rules_for_names(self):
        template = "{{#each Open Jobs}}{{ Num_Ber }}:{{Flat No}}/{{ who|nobody }}{{#if FLATNO = b 2}}!{{/if}} {{/each}}{{flat no}}"
        jobs = [{"flat no": "B 2", "Flat_No": "wrong"}, {"NUMBER": "x", "Who": None}, {"WHO": " Bo "}]
        self.assertEqual(render(template, {"open_jobs": jobs, "FLAT_NO": 7, "who": "Ann"}).text, "1:B 2/Ann! x:7/nobody 3:7/Bo 7",
                         "'Capitals, spaces and underscores in names make no difference', 'the first one counts' and 'a name is looked up in "
                         "the item first, then in what is around it'")

    def test_line_put_together_from_items_and_conditions(self):
        template = "a{{#each x}}{{#if b}}\n{{b}}{{else}}{{c}}{{/if}}{{/each}}\n \u00a0{{#each x}}{{c}}{{/each}}\n{{#each x}}{{/each}}\nz\n"
        items = [{"b": "", "c": ""}, {"b": "1\n2", "c": " "}, {"b": "0", "c": ""}]
        self.assertEqual(render(template, {"x": items}), ("a\n1\n2\n\nz\n", []),
                         "'If a line has at least one field and only spaces are left after filling in, the line is removed', 'a line can be put "
                         "together from several parts' and 'All rules in `docs/syntax.md` hold for the lines inside'")

    def test_speed_with_lists(self):
        row = "".join(f"{{{{Column {n % 60}}}}} {{{{column_{n * 7 % 60}|none}}}} text\n" for n in range(100))
        template = row + "{{#each jobs}}\n - {{date}}: {{what|?}} for {{column 3}}\n{{else}}\nnone\n{{/each}}\n" + row
        records = ({**{f"column_{n}": f"value {n} {row}" for n in range(60)}, "jobs": [{"date": n, "what": "tap"} for n in range(row % 4)]}
                   for row in range(5000))
        began = time.process_time()
        for count, found in enumerate(render_all(template, records)):
            self.assertLess(time.process_time() - began, 10, f"'With `render_all` that should take less than 10 seconds', only {count} notices")
        self.assertIn(" - 2: tap for value 3 4999\nvalue 0 4999 value 0 4999 text\n", found.text)


if __name__ == "__main__":
    unittest.main()
