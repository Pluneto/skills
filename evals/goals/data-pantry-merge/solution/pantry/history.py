import copy
import json
import uuid

from . import items, store
from .store import PantryError

CHANGES = {"buy": items.buy, "use": items.use, "count": items.count, "min": items.set_min, "place": items.place,
           "rename": items.rename, "rm": items.remove}


def of(data):
    return data.get("history") or {"start": copy.deepcopy(data["items"]), "commands": []}


def order(command):
    return command["time"], command["turn"], command["id"]


def replay(history):
    found = copy.deepcopy(history["start"])
    for command in sorted(history["commands"], key=order):
        try:
            CHANGES[command["do"]](found, *command["with"])
        except PantryError:
            continue
    return found


def enter(data, do, *values):
    CHANGES[do](copy.deepcopy(data["items"]), *values)
    history = of(data)
    turn = max((command["turn"] for command in history["commands"]), default=0) + 1
    history["commands"].append({"id": uuid.uuid4().hex, "time": store.now(), "turn": turn, "do": do,
                                "with": list(values)})
    data.update(history=history, items=replay(history))


def lower(one, other):
    return min(one, other, key=lambda item: (item.get("qty", 0), json.dumps(item, sort_keys=True)))


def merge(data, other):
    mine, theirs = of(data), of(other)
    start = {**theirs["start"], **mine["start"]}
    for name in theirs["start"].keys() & mine["start"].keys():
        start[name] = lower(mine["start"][name], theirs["start"][name])
    commands = {command["id"]: command for command in mine["commands"] + theirs["commands"]}
    merged = {"start": start, "commands": sorted(commands.values(), key=order)}
    if merged == {**mine, "commands": sorted(mine["commands"], key=order)}:
        return False
    data.update(history=merged, items=replay(merged))
    return True
