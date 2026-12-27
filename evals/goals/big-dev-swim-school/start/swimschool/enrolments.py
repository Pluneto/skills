from . import courses, ledger, log, people
from .errors import Refused, not_found

ACTIVE = "COALESCE(status, 'active') = 'active'"


def get(db, enrolment_id):
    row = db.execute("SELECT id, child_id AS child, course_id AS course, COALESCE(status, 'active') AS status "
                     "FROM enrolments WHERE id = ?", (enrolment_id,)).fetchone()
    if row is None:
        raise not_found()
    return dict(row)


def of_family(db, family_id):
    people.family(db, family_id)
    rows = db.execute("SELECT enrolments.id FROM enrolments JOIN children ON children.id = child_id "
                      "WHERE family_id = ? ORDER BY enrolments.id", (family_id,)).fetchall()
    return [get(db, row["id"]) for row in rows]


def active_courses(db, child_id):
    rows = db.execute(f"SELECT course_id FROM enrolments WHERE child_id = ? AND {ACTIVE}", (child_id,)).fetchall()
    return [courses.get(db, row["course_id"]) for row in rows]


def check_place(db, child, course):
    current = active_courses(db, child["id"])
    if any(other["id"] == course["id"] for other in current):
        raise Refused(409, "already_in")
    if child["level"] != course["level"]:
        raise Refused(409, "wrong_level")
    if not courses.lessons_to_come(course):
        raise Refused(409, "course_over")
    if any(courses.overlap(course, other) for other in current):
        raise Refused(409, "clash")


def add(db, who, child_id, course_id):
    child, course = people.child(db, child_id), courses.get(db, course_id)
    check_place(db, child, course)
    if not courses.free(db, course):
        raise Refused(409, "full")
    enrolment_id = db.execute("INSERT INTO enrolments (child_id, course_id, status) VALUES (?, ?, 'active')",
                              (child_id, course_id)).lastrowid
    count = len(courses.lessons_to_come(course))
    ledger.add(db, child["family"], "charge", count * courses.lesson_price(course),
               f"{course['name']}, {child['name']}: {count} lessons")
    log.write(db, who, "enrol", f"enrolment {enrolment_id}")
    return get(db, enrolment_id)


def leave(db, who, enrolment_id):
    enrolment = get(db, enrolment_id)
    if enrolment["status"] != "active":
        raise Refused(409, "not_active")
    child, course = people.child(db, enrolment["child"]), courses.get(db, enrolment["course"])
    db.execute("UPDATE enrolments SET status = 'left' WHERE id = ?", (enrolment_id,))
    count = len(courses.lessons_to_come(course))
    ledger.add(db, child["family"], "refund", -count * courses.lesson_price(course),
               f"{course['name']}, {child['name']}: {count} lessons")
    log.write(db, who, "leave", f"enrolment {enrolment_id}")
    return get(db, enrolment_id)
