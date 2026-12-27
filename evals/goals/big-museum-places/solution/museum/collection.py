import re
from datetime import date

from .clock import now
from .errors import NotFound, Refused
from .names import levels, natural, plain, tidy
from .store import Store, ensure_place
from .tree import Tree

COLUMNS = "id, number, title, place, size, borrower, until"


def as_object(tree, row):
    _, number, title, place, size, borrower, until = row
    return {"id": number, "title": title, "place": tree.path(place), "size": size,
            "loan": {"to": borrower, "until": until} if borrower is not None else None}


def in_order(tree, rows):
    return [as_object(tree, row) for row in sorted(rows, key=lambda row: natural(row[1]))]


def object_row(db, object_id):
    row = db.execute(f"SELECT {COLUMNS} FROM objects WHERE key = ? ORDER BY id", (object_id.strip().casefold(),)).fetchone()
    if row is None:
        raise NotFound(f"no object '{object_id}'")
    return row


def note(db, number, before, after, why, by):
    if before != after:
        db.execute("INSERT INTO changes (object, at, by, from_place, to_place, why) VALUES (?, ?, ?, ?, ?, ?)",
                   (number, now(), tidy(by or "") or None, before, after, why))


def objects_at(db, places):
    return [row for place in places for row in db.execute("SELECT id, place FROM objects WHERE place = ? ORDER BY id", (place,))]


def change_place(db, tree, place, why, by, statement, values):
    affected = objects_at(db, tree.inside(place))
    before = {number: tree.path(at) for number, at in affected}
    db.execute(statement, values)
    later = Tree(db)
    for number, at in affected:
        note(db, number, before[number], later.path(at), why, by)


class Collection:
    def __init__(self, path):
        self._store = Store(path)

    def add(self, object_id, title, place, size=1, by=None):
        object_id, title = object_id.strip(), tidy(title)
        if not object_id or not title:
            raise ValueError("an object needs a number and a title")
        if type(size) is not int or size < 1:
            raise ValueError("the size is a whole number of at least 1")
        with self._store.changing() as db:
            tree = Tree(db)
            if db.execute("SELECT 1 FROM objects WHERE key = ?", (object_id.casefold(),)).fetchone():
                raise Refused(f"{object_id} exists already")
            target = tree.find(place)
            tree.check_room(target, size)
            added = db.execute("INSERT INTO objects (number, key, title, place, size) VALUES (?, ?, ?, ?, ?)",
                               (object_id, object_id.casefold(), title, target, size))
            note(db, added.lastrowid, None, tree.path(target), "added", by)

    def get(self, object_id):
        with self._store.reading() as db:
            return as_object(Tree(db), object_row(db, object_id))

    def find(self, text):
        words, start = plain(text).split(), text.strip().casefold()
        with self._store.reading() as db:
            rows = db.execute(f"SELECT {COLUMNS} FROM objects ORDER BY id").fetchall()
            return in_order(Tree(db), [row for row in rows if words and (
                all(word in plain(row[2]) for word in words) or row[1].casefold().startswith(start))])

    def move(self, object_id, place, by=None):
        with self._store.changing() as db:
            tree = Tree(db)
            number, name, _, source, size, borrower, _ = object_row(db, object_id)
            target = tree.find(place)
            if borrower is not None:
                raise Refused(f"{name} is on loan")
            tree.check_room(target, size, source)
            db.execute("UPDATE objects SET place = ? WHERE id = ?", (target, number))
            note(db, number, tree.path(source), tree.path(target), "moved", by)

    def lend(self, object_id, to, until):
        with self._store.changing() as db:
            number, name, *_, borrower, _ = object_row(db, object_id)
            if not tidy(to) or not re.fullmatch(r"\d{4}-\d\d-\d\d", until):
                raise ValueError("a loan needs a borrower and a day")
            date.fromisoformat(until)
            if borrower is not None:
                raise Refused(f"{name} is on loan")
            db.execute("UPDATE objects SET borrower = ?, until = ? WHERE id = ?", (tidy(to), until, number))

    def bring_back(self, object_id):
        with self._store.changing() as db:
            number, name, *_, borrower, _ = object_row(db, object_id)
            if borrower is None:
                raise Refused(f"{name} is not on loan")
            db.execute("UPDATE objects SET borrower = NULL, until = NULL WHERE id = ?", (number,))

    def objects_in(self, place):
        with self._store.reading() as db:
            tree = Tree(db)
            inside = set(tree.inside(tree.find(place)))
            return in_order(tree, [row for row in db.execute(f"SELECT {COLUMNS} FROM objects ORDER BY id") if row[3] in inside])

    def places(self):
        with self._store.reading() as db:
            tree = Tree(db)
            return [{"place": tree.path(place), "capacity": tree.rows[place][2], "used": tree.used(place)} for place in tree.in_order()]

    def add_place(self, place, capacity=None):
        if capacity is not None and (type(capacity) is not int or capacity < 0):
            raise ValueError("the capacity is a whole number")
        levels(place)
        with self._store.changing() as db:
            number, _ = ensure_place(db, place)
            if capacity is not None:
                db.execute("UPDATE places SET capacity = ? WHERE id = ?", (capacity, number))

    def rename_place(self, place, name, by=None):
        name = tidy(name)
        with self._store.changing() as db:
            tree = Tree(db)
            number = tree.find(place)
            if not name or "/" in name:
                raise ValueError(f"'{name}' is not a name")
            self._check_name(tree, tree.rows[number][0], name, number)
            change_place(db, tree, number, "renamed", by, "UPDATE places SET name = ?, key = ? WHERE id = ?", (name, name.casefold(), number))

    def _check_name(self, tree, parent, name, number):
        other = tree.children.get(parent, {}).get(name.casefold(), number)
        if other != number:
            raise Refused(f"there is already a place '{tree.path(other)}'")

    def move_place(self, place, parent, by=None):
        with self._store.changing() as db:
            tree = Tree(db)
            number, target = tree.find(place), 0 if parent is None else tree.find(parent)
            if target == tree.rows[number][0]:
                return
            if number in tree.chain(target):
                raise Refused(f"'{tree.path(number)}' can't be moved into itself")
            self._check_name(tree, target, tree.rows[number][1], number)
            tree.check_room(target, tree.used(number), number)
            change_place(db, tree, number, "place moved", by, "UPDATE places SET parent = ? WHERE id = ?", (target, number))

    def remove_place(self, place):
        with self._store.changing() as db:
            tree = Tree(db)
            number = tree.find(place)
            if tree.children.get(number) or tree.used(number):
                raise Refused(f"'{tree.path(number)}' is not empty")
            db.execute("DELETE FROM places WHERE id = ?", (number,))

    def history(self, object_id):
        with self._store.reading() as db:
            number = object_row(db, object_id)[0]
            rows = db.execute("SELECT at, by, from_place, to_place, why FROM changes WHERE object = ? ORDER BY at, id", (number,))
            return [dict(zip(("at", "by", "from", "to", "why"), row)) for row in rows]

    def where(self, object_id, day):
        day = date.fromisoformat(day).isoformat()
        with self._store.reading() as db:
            number = object_row(db, object_id)[0]
            row = db.execute("SELECT to_place FROM changes WHERE object = ? AND substr(at, 1, 10) <= ? ORDER BY at DESC, id DESC", (number, day)).fetchone()
            return (row or db.execute("SELECT taken_over FROM objects WHERE id = ?", (number,)).fetchone())[0]
