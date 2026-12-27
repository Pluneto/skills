from datetime import date, timedelta

from . import clock, log
from .errors import not_found

FIELDS = ("name", "level", "first_day", "time", "lessons", "places", "price_cents")
LESSON_SECONDS = 45 * 60


def get(db, course_id):
    row = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if row is None:
        raise not_found()
    return dict(row)


def add(db, who, fields):
    course_id = db.execute("INSERT INTO courses (name, level, first_day, time, lessons, places, price_cents) "
                           "VALUES (:name, :level, :first_day, :time, :lessons, :places, :price_cents)",
                           fields).lastrowid
    log.write(db, who, "add_course", f"course {course_id}")
    return view(db, get(db, course_id))


def taken(db, course_id):
    return db.execute("SELECT COUNT(*) FROM enrolments WHERE course_id = ? AND COALESCE(status, 'active') = 'active'",
                      (course_id,)).fetchone()[0]


def free(db, course):
    return max(0, course["places"] - taken(db, course["id"]))


def view(db, course):
    return {**course, "free": free(db, course)}


def listing(db, level=None):
    rows = db.execute("SELECT * FROM courses ORDER BY first_day, id").fetchall()
    return [view(db, dict(row)) for row in rows if level is None or row["level"] == level]


def lesson_days(course):
    first = date.fromisoformat(course["first_day"])
    return [(first + timedelta(weeks=week)).isoformat() for week in range(course["lessons"])]


def lessons_to_come(course):
    now = clock.now()
    moments = [clock.at_school(day, course["time"]) for day in lesson_days(course)]
    return [moment for moment in moments if moment > now]


def lesson_price(course):
    return (2 * course["price_cents"] + course["lessons"]) // (2 * course["lessons"])


def overlap(one, other):
    return any(abs(a - b) < LESSON_SECONDS for a in lessons_to_come(one) for b in lessons_to_come(other))


def register(db, course_id):
    get(db, course_id)
    rows = db.execute("SELECT children.id AS child, children.name, families.name AS family FROM enrolments "
                      "JOIN children ON children.id = child_id JOIN families ON families.id = family_id "
                      "WHERE course_id = ? AND COALESCE(status, 'active') = 'active' "
                      "ORDER BY children.name, children.id", (course_id,))
    return [dict(row) for row in rows]
