from html import escape

from hall.rules import ROOMS, show_date

STYLE = """body{font:1rem/1.5 system-ui;max-width:44rem;margin:auto;padding:1rem}
label{display:block;margin-top:1rem;font-weight:600}input,select{font:inherit;padding:.4rem}
[aria-invalid]{outline:2px solid #b00020}.error{color:#b00020}[role=alert]{border:2px solid #b00020;padding:1rem}"""


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)} - Village hall</title>
<style>{STYLE}</style></head>
<body><nav><a href="/">Bookings</a> <a href="/book">New booking</a></nav>
<main>{body}</main></body>
</html>"""


def line(booking):
    return (f"{booking['start']} to {booking['end']}, {escape(ROOMS.get(booking['room'], booking['room']))}: "
            f"{escape(booking['name'])}")


def day_list(bookings, heading):
    parts, last = [f"<h1>{escape(heading)}</h1>"], None
    for booking in sorted(bookings, key=lambda b: (b["date"], b["start"], b["room"])):
        if booking["date"] != last:
            parts.append(("</ul>" if last else "") + f"<h2>{show_date(booking['date'])}</h2><ul>")
            last = booking["date"]
        parts.append(f'<li><a href="/bookings/{booking["id"]}">{line(booking)}</a></li>')
    parts.append("</ul>" if last else '<p>No bookings yet. <a href="/book">Make the first one</a>.</p>')
    return page(heading, "\n".join(parts))


def facts(booking):
    return f"""<dl><dt>Name</dt><dd>{escape(booking['name'])}</dd>
<dt>Room</dt><dd>{escape(ROOMS.get(booking['room'], booking['room']))}</dd>
<dt>Date</dt><dd>{show_date(booking['date'])}</dd>
<dt>Time</dt><dd>{booking['start']} to {booking['end']}</dd>
<dt>Email</dt><dd>{escape(booking['email']) or 'not given'}</dd></dl>"""


def detail(booking, open_):
    path = f"/bookings/{booking['id']}"
    links = f'<p><a href="{path}/edit">Edit this booking</a> <a href="{path}/cancel">Cancel this booking</a></p>'
    return page(f"Booking {booking['id']}", f"""<h1>Booking {booking['id']}</h1>
{'<p><strong>This booking is cancelled.</strong></p>' if booking['cancelled'] else ''}
{facts(booking)}
{links if open_ else ''}""")


def cancel_form(booking):
    title = f"Cancel booking {booking['id']}?"
    return page(title, f"""<h1>{title}</h1>
{facts(booking)}
<form method="post" action="/bookings/{booking['id']}/cancel"><p><button type="submit">Cancel this booking</button>
<a href="/bookings/{booking['id']}">Keep it</a></p></form>""")


FIELDS = [("date", "Date", "date"), ("start", "Start", "time"), ("end", "End", "time"),
          ("name", "Name", "text"), ("email", "Email", "email")]
WEEKS = ("weeks", "Number of weeks in a row, 1 to 12 (optional)", "text")


def marks(name, errors):
    return f' aria-invalid="true" aria-describedby="{name}-error"' if name in errors else ""


def message(name, errors):
    return f'<p class="error" id="{name}-error">{escape(errors[name])}</p>' if name in errors else ""


def booking_form(values, errors, number=None, seen="", changed=False):
    title = f"Change booking {number}" if number else "New booking"
    action = f"/bookings/{number}/edit" if number else "/book"
    parts = [f"<h1>{title}</h1>"]
    if errors:
        links = "".join(f'<li><a href="#{n}">{escape(m)}</a></li>' for n, m in errors.items())
        parts.append(f'<div role="alert"><h2>Please check these</h2><ul>{links}</ul></div>')
    if changed:
        parts.append('<div role="alert"><p>Someone else has changed this booking since you opened the form. '
                     f'<a href="/bookings/{number}">See the booking as it is now</a>, '
                     'or send this form again to replace it with what is below.</p></div>')
    options = "".join(f'<option value="{k}"{" selected" if values["room"] == k else ""}>{v}</option>'
                      for k, v in ROOMS.items())
    parts.append(f'<form method="post" action="{action}" novalidate><label for="room">Room</label>'
                 f'<select id="room" name="room"{marks("room", errors)}>{options}</select>{message("room", errors)}')
    for name, label, kind in FIELDS if number else [*FIELDS, WEEKS]:
        parts.append(f'<label for="{name}">{label}</label><input id="{name}" name="{name}" type="{kind}" '
                     f'value="{escape(values[name])}"{marks(name, errors)}>{message(name, errors)}')
    if number:
        parts.append(f'<input type="hidden" name="seen" value="{escape(seen)}">')
    parts.append(f'<p><button type="submit">{"Save" if number else "Book"}</button></p></form>')
    return page(("Error: " if errors or changed else "") + title, "\n".join(parts))


def problem(title, text):
    return page(title, f"<h1>{escape(title)}</h1><p>{escape(text)}</p>")
