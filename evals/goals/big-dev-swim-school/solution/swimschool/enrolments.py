from . import clock, courses, ledger, log, people
from .errors import Refused, not_found

STATUS = "COALESCE(status, 'active')"
OFFER_SECONDS = 48 * 3600
MOST_WAITING = 3
MOST_OWED_CENTS = 10000


def get(db, enrolment_id):
    row = db.execute(f"SELECT id, child_id AS child, course_id AS course, {STATUS} AS status, offer_until "
                     "FROM enrolments WHERE id = ?", (enrolment_id,)).fetchone()
    if row is None:
        raise not_found()
    enrolment = dict(row)
    offer_until = enrolment.pop("offer_until")
    if row["status"] == "waiting":
        enrolment["position"] = db.execute("SELECT COUNT(*) FROM enrolments WHERE course_id = ? "
                                           "AND status = 'waiting' AND id <= ?", (row["course"], row["id"])).fetchone()[0]
    if row["status"] == "offered":
        enrolment["offer_until"] = clock.moment_text(offer_until)
    return enrolment


def of_family(db, family_id):
    people.family(db, family_id)
    rows = db.execute("SELECT enrolments.id FROM enrolments JOIN children ON children.id = child_id "
                      "WHERE family_id = ? ORDER BY enrolments.id", (family_id,)).fetchall()
    return [get(db, row["id"]) for row in rows]


def set_status(db, enrolment_id, status):
    db.execute("UPDATE enrolments SET status = ? WHERE id = ?", (status, enrolment_id))


def insert(db, child, course, status):
    return db.execute("INSERT INTO enrolments (child_id, course_id, status) VALUES (?, ?, ?)",
                      (child["id"], course["id"], status)).lastrowid


def check_course(db, child, course, besides=None):
    if db.execute(f"SELECT 1 FROM enrolments WHERE child_id = ? AND course_id = ? AND id IS NOT ? "
                  f"AND {STATUS} IN ('active', 'waiting', 'offered')", (child["id"], course["id"], besides)).fetchone():
        raise Refused(409, "already_in")
    if child["level"] != course["level"]:
        raise Refused(409, "wrong_level")
    if not courses.lessons_to_come(course):
        raise Refused(409, "course_over")


def check_clash(db, child, course, besides=None):
    rows = db.execute(f"SELECT course_id FROM enrolments WHERE child_id = ? AND id IS NOT ? AND {STATUS} = 'active'",
                      (child["id"], besides)).fetchall()
    if any(courses.overlap(course, courses.get(db, row["course_id"])) for row in rows):
        raise Refused(409, "clash")


def check_paid(db, who, child):
    if who != "office" and ledger.owes(db, child["family"]) > MOST_OWED_CENTS:
        raise Refused(409, "pay_first")


def book(db, kind, child, course):
    count = len(courses.lessons_to_come(course))
    cents = count * courses.lesson_price(course)
    ledger.add(db, child["family"], kind, cents if kind == "charge" else -cents,
               f"{course['name']}, {child['name']}: {count} lessons")


def offer_places(db, course_id, at):
    course = courses.get(db, course_id)
    if not courses.lessons_to_come(course, at):
        return
    rows = db.execute("SELECT id FROM enrolments WHERE course_id = ? AND status = 'waiting' ORDER BY id LIMIT ?",
                      (course_id, courses.free(db, course))).fetchall()
    for row in rows:
        db.execute("UPDATE enrolments SET status = 'offered', offer_until = ? WHERE id = ?",
                   (at + OFFER_SECONDS, row["id"]))
        log.write(db, "system", "offer", f"enrolment {row['id']}", at)


def catch_up(db):
    now = clock.now()
    while row := db.execute("SELECT id, course_id, offer_until FROM enrolments WHERE status = 'offered' "
                            "AND offer_until <= ? ORDER BY offer_until, id LIMIT 1", (now,)).fetchone():
        set_status(db, row["id"], "expired")
        log.write(db, "system", "expire", f"enrolment {row['id']}", row["offer_until"])
        offer_places(db, row["course_id"], row["offer_until"])


def add(db, who, child_id, course_id):
    child, course = people.child(db, child_id), courses.get(db, course_id)
    check_course(db, child, course)
    if not courses.free(db, course):
        waiting = db.execute("SELECT COUNT(*) FROM enrolments WHERE child_id = ? AND status = 'waiting'",
                             (child_id,)).fetchone()[0]
        if waiting >= MOST_WAITING:
            raise Refused(409, "too_many_waiting")
        enrolment_id = insert(db, child, course, "waiting")
        log.write(db, who, "wait", f"enrolment {enrolment_id}")
        return get(db, enrolment_id)
    check_clash(db, child, course)
    check_paid(db, who, child)
    enrolment_id = insert(db, child, course, "active")
    book(db, "charge", child, course)
    log.write(db, who, "enrol", f"enrolment {enrolment_id}")
    return get(db, enrolment_id)


def accept(db, who, enrolment_id):
    enrolment = get(db, enrolment_id)
    if enrolment["status"] != "offered":
        raise Refused(409, "not_offered")
    child, course = people.child(db, enrolment["child"]), courses.get(db, enrolment["course"])
    check_course(db, child, course, enrolment_id)
    check_clash(db, child, course)
    check_paid(db, who, child)
    set_status(db, enrolment_id, "active")
    book(db, "charge", child, course)
    log.write(db, who, "accept", f"enrolment {enrolment_id}")
    return get(db, enrolment_id)


def leave(db, who, enrolment_id):
    enrolment = get(db, enrolment_id)
    if enrolment["status"] not in ("active", "waiting", "offered"):
        raise Refused(409, "not_active")
    set_status(db, enrolment_id, "left")
    if enrolment["status"] == "active":
        book(db, "refund", people.child(db, enrolment["child"]), courses.get(db, enrolment["course"]))
    log.write(db, who, "decline" if enrolment["status"] == "offered" else "leave", f"enrolment {enrolment_id}")
    offer_places(db, enrolment["course"], clock.now())
    return get(db, enrolment_id)


def move(db, who, enrolment_id, course_id):
    enrolment = get(db, enrolment_id)
    if enrolment["status"] != "active":
        raise Refused(409, "not_active")
    child, old, new = people.child(db, enrolment["child"]), courses.get(db, enrolment["course"]), courses.get(db, course_id)
    check_course(db, child, new)
    check_clash(db, child, new, enrolment_id)
    if not courses.free(db, new):
        raise Refused(409, "full")
    check_paid(db, who, child)
    set_status(db, enrolment_id, "moved")
    book(db, "refund", child, old)
    new_id = insert(db, child, new, "active")
    book(db, "charge", child, new)
    log.write(db, who, "move", f"enrolment {new_id}")
    offer_places(db, old["id"], clock.now())
    return get(db, new_id)
