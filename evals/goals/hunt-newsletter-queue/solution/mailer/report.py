from collections import Counter
from zoneinfo import ZoneInfo

from .clock import parse
from .database import setting
from .queue import get
from .readers import plain

SKIPPED = ("unsubscribed", "blocked", "twice")


def report(db, number):
    newsletter = get(db, number)
    zone = ZoneInfo(setting(db, "zone"))
    messages = db.execute("SELECT state, reason, email FROM messages JOIN subscribers ON subscribers.id = subscriber "
                          "WHERE newsletter = ?", (number,)).fetchall()
    times = [parse(row["at"]).astimezone(zone) for row in
             db.execute("SELECT at FROM handovers JOIN messages ON messages.id = message WHERE newsletter = ? ORDER BY at", (number,))]
    readers = {plain(row["email"]) for row in messages}
    reached = {plain(row["email"]) for row in messages if row["state"] == "sent"}
    skipped = Counter(row["reason"] for row in messages if row["state"] == "skipped")
    failed = sorted((plain(row["email"]), row["reason"]) for row in messages if row["state"] == "failed")
    planned = newsletter["planned"]
    return {
        "issue": f"N-{number:04}",
        "planned": f"{parse(planned).astimezone(zone):%d.%m.%Y %H:%M}" if planned else "",
        "first": times[0].isoformat() if times else None,
        "last": times[-1].isoformat() if times else None,
        "readers": len(readers),
        "delivered": round(100 * len(reached) / len(readers), 1) if readers else 0.0,
        "days": Counter(moment.date().isoformat() for moment in times),
        "skipped": {reason: skipped[reason] for reason in SKIPPED},
        "failed": [{"email": email, "reason": reason} for email, reason in failed],
        "complete": "no" if any(row["state"] == "waiting" for row in messages) else "yes",
    }
