from datetime import date, timedelta

from . import people
from .errors import AskError
from .values import today


def appoint(con, name, first, last):
    person = people.acting(con)
    deputy = people.find(con, name)
    if deputy["id"] == person["id"]:
        raise AskError("you can't be your own deputy")
    if last < first:
        raise AskError("the last day is before the first")
    if con.execute("SELECT 1 FROM deputies WHERE person_id = ? AND first <= ? AND last >= ?",
                   (person["id"], last, first)).fetchone():
        raise AskError("you have a deputy on some of these days already")
    con.execute("INSERT INTO deputies (person_id, deputy_id, first, last) VALUES (?, ?, ?, ?)",
                (person["id"], deputy["id"], first, last))
    people.note(con, person["name"], f"deputy {deputy['name']} {first} {last}")


def end(con):
    person = people.acting(con)
    yesterday = (date.fromisoformat(today()) - timedelta(days=1)).isoformat()
    removed = con.execute("DELETE FROM deputies WHERE person_id = ? AND first >= ?", (person["id"], today())).rowcount
    ended = con.execute("UPDATE deputies SET last = ? WHERE person_id = ? AND last >= ?",
                        (yesterday, person["id"], today())).rowcount
    if not removed + ended:
        raise AskError("you have no deputy")
    people.note(con, person["name"], "deputy --end")


def stands_for(con, person):
    return con.execute("SELECT p.* FROM deputies d JOIN people p ON p.id = d.person_id WHERE d.deputy_id = ?"
                       " AND d.first <= ? AND d.last >= ? AND NOT p.gone ORDER BY d.id",
                       (person["id"], today(), today())).fetchall()
