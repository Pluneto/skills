import fcntl
from contextlib import contextmanager
from zoneinfo import ZoneInfo

from .clock import later, now, stamp
from .database import setting
from .gateway import LATER, hand_over
from .queue import finish, handed_over, next_due, other_mail
from .readers import Readers

WAITS = (5, 30, 120)
NIGHT = 22
MORNING = 7


def is_open(db):
    moment = now().astimezone(ZoneInfo(setting(db, "zone")))
    return MORNING <= moment.hour < NIGHT and handed_over(db, moment.date()) < int(setting(db, "limit"))


@contextmanager
def only_run(path):
    with open(f"{path}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


def after_try(message, result):
    tries = message["tries"] + 1
    if result == 0:
        return "sent", tries, None, None
    if result != LATER:
        return "failed", tries, None, result if isinstance(result, str) else f"refused ({result})"
    if tries > len(WAITS):
        return "failed", tries, None, "gave up"
    return "waiting", tries, later(WAITS[tries - 1]), None


def give_up_interrupted(db):
    interrupted = db.execute("UPDATE messages SET state = 'failed', reason = 'interrupted', in_hand = 0 WHERE in_hand = 1").rowcount
    db.commit()
    return interrupted


def take(db, message):
    db.execute("BEGIN IMMEDIATE")
    why_not = Readers(db).why_not(message["email"]) or ("twice" if other_mail(db, message) else None)
    if not why_not:
        db.execute("UPDATE messages SET in_hand = 1 WHERE id = ?", (message["id"],))
        db.execute("INSERT INTO handovers (message, at, result) VALUES (?, ?, -1)", (message["id"], stamp(now())))
    else:
        db.execute("UPDATE messages SET state = 'skipped', due = NULL, reason = ? WHERE id = ?", (why_not, message["id"]))
    db.commit()
    return not why_not


def send(db, message):
    try:
        result = hand_over(message)
    except Exception as problem:
        result = str(problem) or type(problem).__name__
    state, *more = after_try(message, result)
    code = result if isinstance(result, int) else -1
    db.execute("UPDATE handovers SET result = ? WHERE id = (SELECT max(id) FROM handovers WHERE message = ?)", (code, message["id"]))
    db.execute("UPDATE messages SET in_hand = 0, state = ?, tries = ?, due = ?, reason = ? WHERE id = ?", (state, *more, message["id"]))
    db.commit()
    return state


def work(db, path):
    states = []
    with only_run(path) as alone:
        if alone:
            states += ["failed"] * give_up_interrupted(db)
            while is_open(db) and (message := next_due(db)):
                if take(db, message):
                    states.append(send(db, message))
            finish(db)
    waiting = db.execute("SELECT count(*) FROM messages WHERE state = 'waiting'").fetchone()[0]
    return states.count("sent"), waiting, states.count("failed")
