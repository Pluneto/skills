import csv
import io

from . import fields, files
from .errors import BookError

HISTORY = ["day", "by", "number", "field", "old", "new"]


class Book:
    def __init__(self):
        self.path = files.folder() / "trees.csv"
        self.columns = ["number", *fields.FIELDS]
        self.trees = {}
        self.others = {}
        self.changes = []
        if self.path.exists():
            self.read()
        path = files.folder() / "next.txt"
        known = int(path.read_text()) if path.exists() else 1
        self.next = max([known, *(number + 1 for number in self.trees)])

    def read(self):
        rows = csv.DictReader(io.StringIO(files.read(self.path), newline=""), delimiter=";")
        if not rows.fieldnames or "number" not in rows.fieldnames:
            raise BookError(f"{self.path} is not a book of trees")
        self.columns = list(rows.fieldnames)
        if "felled" not in self.columns:
            self.columns.insert(self.columns.index("checked") + 1, "felled")
        for row in rows:
            number = int(row["number"])
            self.trees[number] = {name: fields.parse(name, row.get(name) or "") for name in fields.FIELDS}
            self.others[number] = {name: row[name] or "" for name in rows.fieldnames
                                   if name not in (*fields.FIELDS, "number")}

    def get(self, number):
        if number not in self.trees:
            raise BookError(f"there is no tree {number}")
        return self.trees[number]

    def add(self, values, by="office"):
        number = self.next
        self.next += 1
        self.trees[number] = {name: fields.check(name, values.get(name)) for name in fields.FIELDS}
        self.others[number] = {}
        for name, value in self.trees[number].items():
            if value not in (None, ""):
                self.write_down(by, number, name, None, value)
        return number

    def set(self, number, name, value, by="office"):
        tree = self.get(number)
        value = fields.check(name, value)
        if value == tree[name]:
            return False
        if tree["felled"] and name != "note":
            raise BookError(f"tree {number} was felled")
        self.write_down(by, number, name, tree[name], value)
        tree[name] = value
        return True

    def write_down(self, by, number, name, old, new):
        self.changes.append([fields.for_book("checked", files.today()), by, number, name, fields.for_book(name, old),
                             fields.for_book(name, new)])

    def save(self):
        if not self.changes:
            return
        out = io.StringIO()
        writer = csv.writer(out, delimiter=";", lineterminator="\n")
        writer.writerow(self.columns)
        for number in sorted(self.trees):
            row = {**self.others[number], "number": number,
                   **{name: fields.for_book(name, value) for name, value in self.trees[number].items()}}
            writer.writerow([row.get(column, "") for column in self.columns])
        self.save_history()
        files.replace(files.folder() / "next.txt", f"{self.next}\n")
        files.replace(self.path, out.getvalue())
        self.changes = []

    def save_history(self):
        path = files.folder() / "history.csv"
        out = io.StringIO()
        writer = csv.writer(out, delimiter=";", lineterminator="\n")
        if not path.exists():
            writer.writerow(HISTORY)
        writer.writerows(self.changes)
        files.replace(path, (files.read(path) if path.exists() else "") + out.getvalue())


def history(number):
    path = files.folder() / "history.csv"
    if path.exists():
        for row in csv.DictReader(io.StringIO(files.read(path), newline=""), delimiter=";"):
            if row["number"] == str(number):
                yield row
