import json

from . import store
from .errors import LedgerError

KEEP = 50


def path():
    return store.path().with_name(store.path().name + ".history")


def load():
    if not path().exists():
        return {"left": None, "done": [], "undone": []}
    try:
        return json.loads(path().read_text(encoding="utf-8"))
    except ValueError as error:
        raise LedgerError(f"{path()} is damaged, delete it to start a new history: {error}")


def save(history):
    store.write(path(), history, store.mode())


def undoable(history, data):
    return history["done"][::-1] if history["left"] == data else []


def one_line(command):
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode() for c in command)


def record(command, before, after):
    history = load()
    done = history["done"] if history["left"] == before else []
    done.append({"command": one_line(command), "before": before, "after": after})
    save({"left": after, "done": done[-KEEP:], "undone": []})


def move(count, source, target, restores, word):
    history = load()
    data = store.load()
    steps = history[source][-count:][::-1]
    if len(steps) < count:
        raise LedgerError(f"only {len(steps)} to {word}")
    if history["left"] != data:
        raise LedgerError(f"{store.path()} was changed outside ledger, cannot {word}")
    left = {**steps[-1][restores], "next_id": data["next_id"]}
    store.save(left)
    del history[source][-count:]
    history[target].extend(steps)
    save({**history, "left": left})
    return [step["command"] for step in steps]


def undo(count):
    return move(count, "done", "undone", "before", "undo")


def redo(count):
    return move(count, "undone", "done", "after", "redo")
