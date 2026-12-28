import logging

from .clock import later, now, stamp
from .database import setting
from .gateway import LATER, hand_over
from .queue import due, handed_over

WAITS = (5, 30, 120)
NIGHT = 22
MORNING = 7


def is_night():
    return not MORNING <= now().hour < NIGHT


def after_try(message, result):
    tries = message["tries"] + 1
    if result == 0:
        return "sent", tries, None, None
    if result != LATER:
        return "failed", tries, None, f"refused ({result})"
    if tries > len(WAITS):
        return "failed", tries, None, "gave up"
    return "waiting", tries, later(WAITS[tries - 1]), None


def work(db):
    results, handovers = [], []
    messages = due(db)
    room = int(setting(db, "limit")) - handed_over(db, stamp(now())[:10])
    if not is_night():
        for message in messages[:max(room, 0)]:
            try:
                result = hand_over(message)
            except Exception as problem:
                logging.debug("stopped: %s", problem)
                break
            handovers.append((message["id"], stamp(now()), result))
            results.append((*after_try(message, result), message["id"]))
    db.executemany("INSERT INTO handovers (message, at, result) VALUES (?, ?, ?)", handovers)
    db.executemany("UPDATE messages SET state = ?, tries = ?, due = ?, reason = ? WHERE id = ?", results)
    finish(db, {message["newsletter"] for message in messages[:len(results) + 1]})
    db.commit()
    states = [result[0] for result in results]
    waiting = db.execute("SELECT count(*) FROM messages WHERE state = 'waiting'").fetchone()[0]
    return states.count("sent"), waiting, states.count("failed")


def finish(db, newsletters):
    for number in newsletters:
        again = db.execute("SELECT 1 FROM messages WHERE newsletter = ? AND state = 'waiting' AND tries > 0", (number,)).fetchone()
        if not again:
            db.execute("UPDATE newsletters SET finished = ? WHERE id = ?", (stamp(now()), number))
