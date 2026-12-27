from hall.rules import ROOMS


def text(value):
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def calendar(bookings):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//village hall//bookings//EN"]
    for booking in bookings:
        if booking["cancelled"]:
            continue
        day = booking["date"].replace("-", "")
        lines += ["BEGIN:VEVENT", f"UID:booking-{booking['id']}@hall.invalid", f"DTSTAMP:{day}T000000Z",
                  f"DTSTART:{day}T{booking['start'].replace(':', '')}00",
                  f"DTEND:{day}T{booking['end'].replace(':', '')}00",
                  f"SUMMARY:{text(booking['name'])}", f"LOCATION:{ROOMS.get(booking['room'], booking['room'])}",
                  "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR", ""])
