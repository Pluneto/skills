import json

from . import store
from .errors import LedgerError

KEEP = 50


def path():
    return store.path().with_name(store.path().name + ".history")


def load():
    if not path().exists():
        return {"done": [], "undone": []}
    try:
        return json.loads(path().read_text(encoding="utf-8"))
    except ValueError as error:
        raise LedgerError(f"{path()} is damaged, delete it to start a new history: {error}")


def save(history):
    store.write(path(), history, store.mode())


def same(one, other):
    return {**one, "next_id": 0} == {**other, "next_id": 0}


def undoable(history, data):
    steps = []
    for step in reversed(history["done"]):
        if not same(step["after"], data):
            break
        steps.append(step)
        data = step["before"]
    return steps


def record(command, before, after):
    history = load()
    done = list(reversed(undoable(history, before)))
    done.append({"command": command, "before": before, "after": after})
    save({"done": done[-KEEP:], "undone": []})


def move(count, source, target, leaves, restores, word):
    history = load()
    data = store.load()
    steps = history[source][-count:][::-1]
    if len(steps) < count:
        raise LedgerError(f"only {len(steps)} to {word}")
    now = data
    for step in steps:
        if not same(step[leaves], now):
            raise LedgerError(f"{store.path()} was changed outside ledger, cannot {word}")
        now = step[restores]
    store.save({**now, "next_id": max(data["next_id"], now["next_id"])})
    del history[source][-count:]
    history[target].extend(steps)
    save(history)
    return [step["command"] for step in steps]


def undo(count):
    return move(count, "done", "undone", "after", "before", "undo")


def redo(count):
    return move(count, "undone", "done", "before", "after", "redo")
