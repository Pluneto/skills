from . import clock


def write(db, who, action, subject, at=None):
    db.execute("INSERT INTO log (at, who, action, subject) VALUES (?, ?, ?, ?)",
               (clock.now() if at is None else at, who, action, subject))


def lines(db):
    return [{**row, "at": clock.moment_text(row["at"])}
            for row in db.execute("SELECT at, who, action, subject FROM log ORDER BY id")]
