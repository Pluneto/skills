def text(value):
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def calendar(found):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//timetable//EN"]
    for m in found:
        lines += [
            "BEGIN:VEVENT",
            f"UID:{m.course['id']}-{m.number}@timetable",
            f"DTSTAMP:{m.start:%Y%m%dT%H%M%SZ}",
            f"DTSTART:{m.start:%Y%m%dT%H%M%SZ}",
            f"DTEND:{m.end:%Y%m%dT%H%M%SZ}",
            f"SUMMARY:{text(m.course['title'])}",
            f"LOCATION:{text(m.course['room'])}",
            "END:VEVENT",
        ]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])
