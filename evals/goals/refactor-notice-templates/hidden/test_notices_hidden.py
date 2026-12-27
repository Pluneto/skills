import itertools
import json
import random
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from notices import TemplateError, render, render_all


TAG = re.compile(r"\\\{\{|\{\{([^\n]*?)\}\}")
ESCAPED = "\\{{"


def tags_in(text, position=0):
    while True:
        tag = TAG.search(text, position)
        if tag is None:
            return
        if tag[0] == ESCAPED:
            position = tag.start() + 3
        else:
            yield tag
            position = tag.end()


def kind(tag):
    text = tag[1].strip()
    if re.match(r"#if\b", text):
        return "if"
    if text in ("/if", "else"):
        return text
    return "unknown" if text[:1] in ("#", "/") else "field"


def plain(name):
    return re.sub("[ _]+", "", name.lower())


def find_value(record, name):
    for key in record:
        if plain(key) == plain(name):
            value = record[key]
            return "" if value is None else str(value).strip()
    return None


def holds(record, tag):
    name, compare, wanted = tag[1].strip()[3:].partition("=")
    value = find_value(record, name)
    if compare:
        return value is not None and value.lower() == wanted.strip().lower()
    return value is not None and value.lower() not in ("", "0", "no", "false")


def taken_by(template, tag):
    start, end = tag.span()
    line_start = template.rfind("\n", 0, start) + 1
    line_end = template.find("\n", end) + 1 or len(template)
    if template[line_start:start].strip() or template[end:line_end].strip():
        return start, end
    return line_start, line_end


def next_condition(template, start, end):
    depth, opened, middle = 0, None, None
    for tag in tags_in(template, start):
        if tag.start() >= end:
            return None
        what = kind(tag)
        if what == "if":
            depth += 1
            opened = opened or tag
        elif what == "else" and depth == 1:
            middle = tag
        elif what == "/if":
            depth -= 1
            if depth == 0:
                return opened, middle, tag
    return None


def resolve(template, record, start=0, end=None):
    end = len(template) if end is None else end
    page = ""
    while True:
        found = next_condition(template, start, end)
        if found is None:
            return page + template[start:end]
        opened, middle, closed = found
        begin, yes_start = taken_by(template, opened)
        yes_end, following = taken_by(template, closed)
        no_start = no_end = yes_end
        if middle:
            yes_end, no_start = taken_by(template, middle)
        page += template[start:begin]
        if holds(record, opened):
            page += resolve(template, record, yes_start, yes_end)
        else:
            page += resolve(template, record, no_start, no_end)
        start = following


def line_end_of(template):
    return "\r\n" if template.partition("\n")[0].endswith("\r") else "\n"


def fill_line(line, record, missing, line_end):
    position = fields = 0
    while True:
        tag = TAG.search(line, position)
        if tag is None:
            break
        before = line[:tag.start()]
        if tag[0] == ESCAPED:
            line = before + line[tag.start() + 1:]
            position = len(before) + 2
            continue
        fields += 1
        name, _, fallback = tag[1].partition("|")
        value = find_value(record, name) or fallback.strip()
        if not value and find_value(record, name) is None:
            if name.strip() not in missing:
                missing.append(name.strip())
            position = tag.end()
            continue
        column = len(before) - (before.rfind("\n") + 1)
        value = (line_end + " " * column).join(value.splitlines())
        line = before + value + line[tag.end():]
        position = len(before) + len(value)
    return "" if fields and not line.strip() else line


def old_render(template, record):
    missing, page = [], ""
    for line in re.findall(r"[^\n]*\n|[^\n]+", resolve(template, record)):
        page += fill_line(line, record, missing, line_end_of(template))
    return page, missing


NAMES = ("name", "Flat No", "flat_no", "X", "gone", "a", "B")
VALUES = ("", None, 0, 1, "no", "No", "1\n2", "1\r\n\n3 ", " v ", "{{a}}", "\\{{b", "FALSE", False, 2.5, "paid")


def made(rng, end, depth=0):
    page = ""
    for _ in range(rng.randint(1, 5)):
        what = rng.randrange(12)
        if what < 4:
            page += rng.choice(("word", " ", end, end + end, "  ", "\\ ", "\t"))
        elif what < 8:
            page += "{{" + rng.choice(("{} ", "{}", " {}", "{}|", "{}|z z", " {} | q")).format(rng.choice(NAMES)) + "}}"
        elif what == 8:
            page += "\\{{" + rng.choice(("x}}", "#if a}}", " "))
        elif what == 9:
            page += end
        elif depth < 4:
            page += rng.choice(("", "\t", "  ", end))
            page += "{{#if " + rng.choice(("{}", "{} = No", "{}=1")).format(rng.choice(NAMES)) + "}}"
            page += rng.choice(("", end, end, " ")) + made(rng, end, depth + 1)
            if rng.random() < 0.5:
                page += rng.choice(("", end)) + "{{else}}" + rng.choice(("", end)) + made(rng, end, depth + 1)
            page += rng.choice(("", end)) + "{{/if}}" + rng.choice(("", end))
    return page


class Notices(unittest.TestCase):
    def text(self, template, **record):
        return render(template, record).text

    def same_as_before(self, seed, end):
        rng = random.Random(seed)
        for _ in range(3000):
            template = made(rng, end)
            for _ in range(2):
                record = {name: rng.choice(VALUES) for name in rng.sample(NAMES, rng.randint(0, 7)) if name != "gone"}
                self.assertEqual(tuple(render(template, record)), old_render(template, record), (template, record))

    def test_many_templates_give_the_old_text(self):
        self.same_as_before(1, "\n")

    def test_many_templates_with_windows_line_ends(self):
        self.same_as_before(2, "\r\n")

    def test_column_is_counted_on_the_finished_page(self):
        template = "{{a}}{{#if a}} - {{/if}}{{b}} {{c}}|{{gone}}{{c}}\n"
        self.assertEqual(self.text(template, a="x\nyy", b="1", c="p\nq"),
                         "x\nyy - 1 p\n       q|{{gone}}p\n" + " " * 17 + "q\n")

    def test_names(self):
        self.assertEqual(self.text("{{FLAT NO}} {{flatno}} {{Fl_at_No}}", **{"Flat_No": 1, "flat no": 2}), "1 1 1")
        self.assertEqual(self.text("{{a|x}}{{A |x}}", a=None, A="5"), "xx")

    def test_same_template_with_other_records(self):
        template = "{{#if a}}\n{{a}}{{b}}\n{{/if}}\n{{c}}\n"
        record = {"a": 1}
        self.assertEqual(render(template, record), ("1{{b}}\n{{c}}\n", ["b", "c"]))
        record.update(a="no", c="")
        self.assertEqual(render(template, record), ("", []))
        self.assertEqual(render(template, {"a": 1}), ("1{{b}}\n{{c}}\n", ["b", "c"]))

    def test_missing_is_a_fresh_list(self):
        first = render("{{a}} {{ B b }}{{a }}", {})
        first.missing.append("x")
        self.assertEqual(render("{{a}} {{ B b }}{{a }}", {}).missing, ["a", "B b"])
        self.assertIsInstance(first.missing, list)

    def test_next_record_is_read_when_asked_for(self):
        read = []
        results = render_all("{{a}}", (read.append(n) or {"a": n} for n in itertools.count(1)))
        self.assertEqual((next(results).text, read), ("1", [1]))
        self.assertEqual((next(results).text, read), ("2", [1, 2]))

    def problem(self, template, **record):
        with self.assertRaises(TemplateError) as caught:
            render(template, record)
        return str(caught.exception)

    def test_mistakes_with_conditions(self):
        self.assertEqual(self.problem("{{#if a}}\n{{#if b}}\n{{/if}}\n"), "line 1: {{#if}} is never closed")
        self.assertEqual(self.problem("{{#if a}}\n{{#if b}}\n"), "line 2: {{#if}} is never closed")
        self.assertEqual(self.problem("{{#if a}}\n{{#each2 x}}\n{{/if}}\n{{/if}}"), "line 2: unknown tag {{#each2 x}}")
        self.assertEqual(self.problem("\n{{else}}{{/if}}"), "line 2: {{else}} without {{#if}}")
        self.assertEqual(self.problem("{{#if a}}\n{{else}}\n{{ else }}\n"), "line 3: second {{else}}")

    def test_mistakes_with_lists(self):
        self.assertEqual(self.problem("a\n{{#each a}}\n"), "line 2: {{#each}} is never closed")
        self.assertEqual(self.problem("a\n{{/each}}\n"), "line 2: {{/each}} without {{#each}}")
        self.assertEqual(self.problem("{{#each a}}\n{{else}}\n{{else}}\n{{/each}}"), "line 3: second {{else}}")
        self.assertEqual(self.problem("{{#if a}}\n{{#each a}}\n{{/if}}\n{{/each}}"), "line 3: {{/if}} without {{#if}}")
        self.assertEqual(self.problem("{{#each a}}\n{{#if a}}\n{{/each}}\n{{/if}}"), "line 3: {{/each}} without {{#each}}")

    def test_mistake_in_an_unused_part(self):
        self.assertEqual(self.problem("{{#if a}}\n{{#each a}}\n{{#loop}}\n{{/each}}\n{{/if}}"), "line 3: unknown tag {{#loop}}")

    REPAIRS = "Open:\n{{#each repairs}}\n- {{date}}: {{what|no description}}\n{{else}}\nNothing is open.\n{{/each}}\nBye\n"

    def test_list(self):
        self.assertEqual(self.text(self.REPAIRS, Repairs=[{"Date": "1 May", "what": "Tap"}, {"date": "2 May"}]),
                         "Open:\n- 1 May: Tap\n- 2 May: no description\nBye\n")

    def test_empty_or_unknown_list(self):
        for record in ({"repairs": []}, {}):
            self.assertEqual(render(self.REPAIRS, record), ("Open:\nNothing is open.\nBye\n", []))
        self.assertEqual(render("a\n{{#each x}}\n{{b}}\n{{/each}}\nc", {}), ("a\nc", []))

    def test_names_in_the_item_come_first(self):
        template = "{{#each jobs}}{{who}}/{{flat no}}/{{x|-}} {{/each}}{{who}}"
        self.assertEqual(self.text(template, who="Ann", x="X", flat_no=3, jobs=[{"WHO": "Bo"}, {"who": "", "Flat No": 4, "x": None}]),
                         "Bo/3/X /4/- Ann")

    def test_number(self):
        self.assertEqual(self.text("{{number}}:{{#each a}}{{number}}{{#each b}}({{number}}){{/each}}{{Number}} {{/each}}{{number}}",
                                   number=9, a=[{"b": [{}, {}]}, {"number": 7, "b": [{}]}, {"b": []}]), "9:1(1)(2)1 7(1)7 33 9")

    def test_lists_and_conditions_inside_each_other(self):
        template = ("{{#each blocks}}\nBlock {{name}}\n  {{#each flats}}\n  {{#if repairs}}\n    {{#each repairs}}\n"
                    "    {{name}}{{number}}: {{what}} for {{owner}}\n    {{/each}}\n  {{else}}\n    {{name}} is fine\n  {{/if}}\n"
                    "  {{/each}}\n{{/each}}\n")
        blocks = [{"name": "A", "flats": [{"name": "A1", "repairs": [{"what": "tap"}, {"what": "door"}]}, {"name": "A2", "repairs": []}]},
                  {"name": "B", "owner": "Bo", "flats": [{"name": "B1", "repairs": [{"what": "key"}]}, {"name": "B2"}]}]
        self.assertEqual(self.text(template, owner="Ann", blocks=blocks),
                         "Block A\n    A11: tap for Ann\n    A12: door for Ann\n    A2 is fine\n"
                         "Block B\n    B11: key for Bo\n    B2 is fine\n")

    def test_line_rules_inside_a_list(self):
        template = "{{#each a}}\n* {{name}}\n  {{street}}\n  {{extra}}\n\n{{/each}}\nend"
        found = render(template, {"a": [{"name": "Ann", "street": "1 Long Road\nFlat 2", "extra": ""},
                                        {"name": "{{x}}", "street": " ", "extra": "z"}, {"name": "Cy", "street": "", "extra": None}]})
        self.assertEqual(found, ("* Ann\n  1 Long Road\n  Flat 2\n\n* {{x}}\n  z\n\n* Cy\n\nend", []))

    def test_list_on_one_line(self):
        template = "Keys: {{#each keys}}{{#if number = 1}}{{else}}, {{/if}}{{code}}{{/each}}.\n{{#each keys}}{{gone|}}{{note}}{{/each}}\nend\n"
        self.assertEqual(self.text(template, keys=[{"code": "A", "gone": "", "note": ""}, {"code": "B\nC", "gone": "", "note": None}]),
                         "Keys: A, B\n         C.\nend\n")

    def test_missing_fields_in_a_list(self):
        found = render("{{#each a}}\n{{z}} {{ y }}\n{{/each}}\n{{x}}{{z}}", {"a": [{"z": 1}, {"y": 2}]})
        self.assertEqual(found, ("1 {{ y }}\n{{z}} 2\n{{x}}{{z}}", ["y", "z", "x"]))

    def test_windows_line_ends_in_a_list(self):
        self.assertEqual(self.text("{{#each a}}\r\n - {{b}}\r\n{{/each}}\r\n", a=[{"b": "1\n2"}, {"b": 3}]), " - 1\r\n   2\r\n - 3\r\n")

    def cli(self, template, name, data):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "t.txt").write_bytes(template.encode())
            (folder / name).write_text(data, encoding="utf-8")
            run = subprocess.run([sys.executable, "-m", "notices", folder / "t.txt", folder / name, folder / "out"], cwd=PROJECT,
                                 capture_output=True, text=True, timeout=30)
            written = {p.name: p.read_bytes().decode() for p in (folder / "out").glob("*")}
        return run.returncode, run.stdout, run.stderr, written

    def test_command_line_with_json(self):
        data = json.dumps([{"name": "Zoë", "jobs": [{"what": "tap"}]}, {"jobs": []}], ensure_ascii=False)
        self.assertEqual(self.cli("{{name}}\r\n{{#each jobs}}\r\n{{what}}\r\n{{/each}}\r\n", "d.json", data),
                         (1, "2 notices\n", "0002: no field 'name'\n", {"0001.txt": "Zoë\r\ntap\r\n", "0002.txt": "{{name}}\r\n"}))

    def test_command_line_as_before(self):
        self.assertEqual(self.cli("Dear {{name}}\r\n", "d.csv", "name\nAnn\n"), (0, "1 notice\n", "", {"0001.txt": "Dear Ann\r\n"}))
        self.assertEqual(self.cli("\n{{#each a}}", "d.csv", "name\nAnn\n"), (2, "", "line 2: {{#each}} is never closed\n", {}))

    def test_speed(self):
        template = "".join(
            f"{{{{#if column {n % 50}}}}}\n  {{{{Column {n % 60}}}}}   {{{{column {n * 7 % 60}}}}}   {{{{Column_{n * 3 % 60}|none}}}}\n"
            "  {{#if column 7 = x}}\n  Some text {{column 9}}, {{column 10}}\n  {{/if}}\n{{/if}}\n" for n in range(50))
        records = [{f"column_{n}": f"value {n} of {row}" for n in range(60)} for row in range(5000)]
        began = time.process_time()
        for count, result in enumerate(render_all(template, records)):
            self.assertLess(time.process_time() - began, 10, f"only {count} notices")
        self.assertEqual(tuple(result), old_render(template, records[-1]))


if __name__ == "__main__":
    unittest.main()
