from datetime import date, timedelta

from . import clock, ledger, log
from .errors import Refused, invalid, not_found

FIELDS = ("name", "level", "first_day", "time", "lessons", "places", "price_cents")
LESSON_SECONDS = 45 * 60


def get(db, course_id):
    row = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if row is None:
        raise not_found()
    cancelled = db.execute("SELECT date, reason FROM cancelled_lessons WHERE course_id = ? ORDER BY date", (course_id,))
    return {**row, "cancelled": [dict(lesson) for lesson in cancelled]}


def add(db, who, fields):
    course_id = db.execute("INSERT INTO courses (name, level, first_day, time, lessons, places, price_cents) "
                           "VALUES (:name, :level, :first_day, :time, :lessons, :places, :price_cents)",
                           fields).lastrowid
    log.write(db, who, "add_course", f"course {course_id}")
    return view(db, get(db, course_id))


def count(db, course_id, *statuses):
    marks = ", ".join("?" * len(statuses))
    return db.execute("SELECT COUNT(*) FROM enrolments WHERE course_id = ? "
                      f"AND COALESCE(status, 'active') IN ({marks})", (course_id, *statuses)).fetchone()[0]


def free(db, course):
    return max(0, course["places"] - count(db, course["id"], "active", "offered"))


def view(db, course):
    return {**course, "free": free(db, course), "waiting": count(db, course["id"], "waiting")}


def listing(db, level=None):
    rows = db.execute("SELECT id, level FROM courses ORDER BY first_day, id").fetchall()
    return [view(db, get(db, row["id"])) for row in rows if level is None or row["level"] == level]


def lesson_days(course):
    first = date.fromisoformat(course["first_day"])
    return [(first + timedelta(weeks=week)).isoformat() for week in range(course["lessons"])]


def lessons_to_come(course, now=None):
    now = clock.now() if now is None else now
    cancelled = {lesson["date"] for lesson in course["cancelled"]}
    moments = [clock.at_school(day, course["time"]) for day in lesson_days(course) if day not in cancelled]
    return [moment for moment in moments if moment > now]


def lesson_price(course):
    return (2 * course["price_cents"] + course["lessons"]) // (2 * course["lessons"])


def overlap(one, other):
    return any(abs(a - b) < LESSON_SECONDS for a in lessons_to_come(one) for b in lessons_to_come(other))


def register(db, course_id):
    get(db, course_id)
    rows = db.execute("SELECT children.id AS child, children.name, families.name AS family, "
                      "COALESCE(status, 'active') AS status FROM enrolments "
                      "JOIN children ON children.id = child_id JOIN families ON families.id = family_id "
                      "WHERE course_id = ? ORDER BY enrolments.id", (course_id,)).fetchall()

    def with_status(status):
        return [{name: row[name] for name in ("child", "name", "family")} for row in rows if row["status"] == status]

    return {"children": sorted(with_status("active"), key=lambda row: (row["name"], row["child"])),
            "waiting": [{"position": position, **row} for position, row in enumerate(with_status("waiting"), 1)]}


def set_places(db, who, course_id, places):
    get(db, course_id)
    if places < count(db, course_id, "active", "offered"):
        raise Refused(409, "places_taken")
    db.execute("UPDATE courses SET places = ? WHERE id = ?", (places, course_id))
    log.write(db, who, "set_places", f"course {course_id}")


def cancel_lesson(db, who, course_id, day, reason):
    course = get(db, course_id)
    if day not in lesson_days(course):
        raise invalid("date")
    if any(lesson["date"] == day for lesson in course["cancelled"]):
        raise Refused(409, "already_cancelled")
    if clock.at_school(day, course["time"]) <= clock.now():
        raise Refused(409, "too_late")
    db.execute("INSERT INTO cancelled_lessons VALUES (?, ?, ?)", (course_id, day, reason))
    families = db.execute("SELECT family_id FROM enrolments JOIN children ON children.id = child_id "
                          "WHERE course_id = ? AND COALESCE(status, 'active') = 'active' ORDER BY enrolments.id",
                          (course_id,)).fetchall()
    for row in families:
        ledger.add(db, row["family_id"], "credit", -lesson_price(course), f"No lesson {day}: {reason}")
    log.write(db, who, "cancel_lesson", f"course {course_id}")


def lessons_of_family(db, family_id, first, last):
    rows = db.execute("SELECT child_id, course_id FROM enrolments JOIN children ON children.id = child_id "
                      "WHERE family_id = ? AND COALESCE(status, 'active') = 'active'", (family_id,)).fetchall()
    lessons = []
    for row in rows:
        course = get(db, row["course_id"])
        cancelled = {lesson["date"] for lesson in course["cancelled"]}
        lessons += [{"date": day, "time": course["time"], "child": row["child_id"], "course": course["id"],
                     "cancelled": day in cancelled} for day in lesson_days(course) if first <= day <= last]
    return sorted(lessons, key=lambda lesson: (lesson["date"], lesson["time"], lesson["child"], lesson["course"]))
