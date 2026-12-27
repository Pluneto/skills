from html import escape

from desk.claims import OPEN, PAPERS, last_day
from desk.people import is_manager
from desk.rules import KINDS, charity_day, show_day, why_not_discard

STATES = {"here": "Here", "returned": "Returned", "charity": "Given to charity"}
STYLE = """body{font:1rem/1.5 system-ui;max-width:46rem;margin:auto;padding:1rem}
nav a,nav form{margin-right:1rem;display:inline}label{display:block;margin-top:1rem;font-weight:600}
[aria-invalid]{outline:2px solid #b00020}[role=alert]{border:2px solid #b00020;padding:1rem}"""


def token_field(person):
    return f'<input type="hidden" name="token" value="{escape(person["token"])}">'


def nav(person, waiting):
    if not person:
        return '<nav><a href="/">Things we found</a></nav>'
    return (f'<nav><a href="/">Public list</a> <a href="/desk">Everything</a> <a href="/desk/new">Add</a> <a href="/desk/claims">Claims ({waiting})</a>'
            f'<form method="post" action="/sign-out">{token_field(person)}<button>Sign out {escape(person["user"])}</button></form></nav>')


def page(title, body, person=None):
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)} - Lost property</title>
<style>{STYLE}</style></head>
<body>{nav(person, person["waiting"] if person else 0)}<main><h1>{escape(title)}</h1>
{body}</main></body>
</html>"""


def problem(title, text, person=None):
    return page(title, f"<p>{escape(text)}</p>", person)


def public_list(items, kind, reserved):
    kinds = " ".join(f'<a href="/?kind={k}">{v}</a>' for k, v in KINDS.items())
    rows = "".join(f'<li><a href="/items/{i["id"]}">{escape(i["what"])}</a>, found on {show_day(i["found"])}'
                   f'{". Reserved" if i["id"] in reserved else ""}</li>' for i in items)
    return page("Things we found", f"<p>{kinds}</p>" + (f"<ul>{rows}</ul>" if rows else "<p>Nothing at the moment.</p>"))


def facts(item):
    return f"""<dl><dt>Kind</dt><dd>{escape(KINDS.get(item['kind'], item['kind']))}</dd>
<dt>Found</dt><dd>{show_day(item['found'])}, {escape(item['where'])}</dd>"""


def public_item(item, reserved):
    if reserved:
        text = "<p>Reserved. Somebody has shown that this is theirs.</p>"
    else:
        text = f'<p>Is this yours? <a href="/items/{item["id"]}/claim">Claim it</a>, or come to the desk, every day from 9 to 5.</p>'
    return page(item["what"], facts(item) + "</dl>" + text)


def staff_list(items, person):
    rows = "".join(f'<tr><td>{i["id"]}</td><td><a href="/desk/items/{i["id"]}">{escape(i["what"])}</a></td>'
                   f'<td>{show_day(i["found"])}</td><td>{STATES[i["state"]]}</td></tr>' for i in items)
    return page("Everything", f"<table><tr><th>Number</th><th>What</th><th>Found</th><th>State</th></tr>{rows}</table>", person)


def staff_item(item, person, claims):
    history = "".join(f"<li>{show_day(e['on'])}: {escape(e['did'])} by {escape(e['by'])}</li>" for e in item["history"])
    parts = [facts(item), f"""<dt>State</dt><dd>{STATES[item['state']]}</dd>
<dt>Private note</dt><dd>{escape(item['private']) or 'none'}</dd>
<dt>Valuable</dt><dd>{'yes' if item['valuable'] else 'no'}</dd></dl><h2>History</h2><ul>{history}</ul>"""]
    if claims:
        links = "".join(f'<li><a href="/desk/claims/{c["code"]}">Claim {c["code"]}</a>: {c["state"]}</li>' for c in claims)
        parts.append(f"<h2>Open claims</h2><ul>{links}</ul>")
    if item["state"] == "here" and is_manager(person) and not claims:
        if why_not_discard(item):
            parts.append(f"<p>Kept until {show_day(charity_day(item).isoformat())}.</p>")
        else:
            parts.append(f'<form method="post" action="/desk/items/{item["id"]}/discard">{token_field(person)}'
                         '<button>Give to charity</button></form>')
    return page(item["what"], "\n".join(parts), person)


def alert(errors):
    links = "".join(f'<li><a href="#{name}">{escape(text)}</a></li>' for name, text in errors.items())
    return f'<div role="alert"><h2>Please check these</h2><ul>{links}</ul></div>' if errors else ""


def field(name, label, values, errors, kind="text"):
    marks = f' aria-invalid="true" aria-describedby="{name}-error"' if name in errors else ""
    text = f'<p id="{name}-error">{escape(errors[name])}</p>' if name in errors else ""
    return (f'<label for="{name}">{label}</label><input id="{name}" name="{name}" type="{kind}" '
            f'value="{escape(values.get(name, ""))}"{marks}>{text}')


def area(name, label, values, errors):
    marks = f' aria-invalid="true" aria-describedby="{name}-error"' if name in errors else ""
    text = f'<p id="{name}-error">{escape(errors[name])}</p>' if name in errors else ""
    return (f'<label for="{name}">{label}</label><textarea id="{name}" name="{name}" rows="4"{marks}>\n'
            f'{escape(values.get(name, ""))}</textarea>{text}')


def claim_form(item, values, errors):
    body = f"""{alert(errors)}<form method="post" action="/items/{item['id']}/claim" novalidate>
{field('name', 'Your name', values, errors)}
{field('contact', 'Your email address or phone number', values, errors)}
{area('proof', 'What can only the owner know about it?', values, errors)}
<p><button>This is mine</button></p></form>"""
    return page(("Error: " if errors else "") + f"Claim: {item['what']}", body)


def standing(claim, item):
    parts = [f"<dt>Thing</dt><dd>{escape(item['what'])}</dd><dt>Claimed on</dt><dd>{show_day(claim['made'])}</dd>",
             f"<dt>State</dt><dd>{claim['state']}</dd>"]
    if claim["state"] == "declined":
        parts.append(f"<dt>Reason</dt><dd>{escape(claim['reason'])}</dd>")
    if claim["state"] == "accepted":
        parts.append(f"<dt>Last day to collect it</dt><dd>{show_day(last_day(claim).isoformat())}</dd>")
    return "\n".join(parts)


def visitor_claim(claim, item):
    given = "".join(f"<dt>{label}</dt><dd>{escape(claim.get(name, 'deleted'))}</dd>"
                    for name, label in (("name", "Your name"), ("contact", "Contact"), ("proof", "What you told us")))
    button = (f'<form method="post" action="/claims/{claim["code"]}/withdraw"><button>Withdraw this claim</button></form>'
              if claim["state"] in OPEN else "")
    return page(f"Your claim {claim['code']}", f"<dl>{standing(claim, item)}{given}</dl>{button}")


def claim_list(waiting, accepted, items, person):
    def rows(claims, day):
        return "".join(f'<li><a href="/desk/claims/{c["code"]}">Claim {c["code"]}: {escape(items[c["item"]]["what"])}</a>, {day(c)}</li>'
                       for c in claims)
    first = rows(waiting, lambda c: f"since {show_day(c['made'])}") or "<li>None</li>"
    second = rows(accepted, lambda c: f"until {show_day(last_day(c).isoformat())}") or "<li>None</li>"
    return page("Claims", f"<h2>Waiting</h2><ol>{first}</ol><h2>Accepted</h2><ol>{second}</ol>", person)


def staff_claim(claim, item, person, may_decide, blocked, errors=None, values=None):
    errors, values = errors or {}, values or {}
    path = f"/desk/claims/{claim['code']}"
    given = "".join(f"<dt>{label}</dt><dd>{escape(claim.get(name, 'deleted'))}</dd>"
                    for name, label in (("name", "Name"), ("contact", "Contact"), ("proof", "Proof")))
    if claim["state"] == "collected":
        given += f"<dt>Paper</dt><dd>{escape(claim.get('paper', 'deleted'))}</dd>"
    parts = [alert(errors), f"<dl>{standing(claim, item)}{given}<dt>Private note</dt><dd>{escape(item['private']) or 'none'}</dd></dl>",
             f'<p><a href="/desk/items/{item["id"]}">See the thing</a></p>']
    if claim["state"] == "waiting" and may_decide:
        if not blocked:
            parts.append(f'<form method="post" action="{path}/accept">{token_field(person)}<button>Accept</button></form>')
        parts.append(f'<form method="post" action="{path}/decline" novalidate>{token_field(person)}'
                     f'{field("reason", "Reason, which the visitor can read", values, errors)}<p><button>Decline</button></p></form>')
    elif claim["state"] == "waiting":
        parts.append("<p>This is valuable, so a manager decides.</p>")
    if claim["state"] == "accepted":
        options = "".join(f"<option{' selected' if values.get('paper') == p else ''}>{p}</option>" for p in PAPERS)
        marks = ' aria-invalid="true"' if "paper" in errors else ""
        parts.append(f'<form method="post" action="{path}/collect">{token_field(person)}<label for="paper">Paper they have shown</label>'
                     f'<select id="paper" name="paper"{marks}>{options}</select><p><button>Hand over</button></p></form>')
    return page(("Error: " if errors else "") + f"Claim {claim['code']}", "\n".join(parts), person)


def item_form(values, errors, person):
    options = "".join(f'<option value="{k}"{" selected" if values.get("kind") == k else ""}>{v}</option>' for k, v in KINDS.items())
    title = "Add a thing"
    body = f"""{alert(errors)}<form method="post" action="/desk/new" novalidate>{token_field(person)}
{field('what', 'What is it?', values, errors)}
<label for="kind">Kind</label><select id="kind" name="kind">{options}</select>
{field('found', 'Found on', values, errors, 'date')}
{field('where', 'Where', values, errors)}
{field('private', 'Private note: what only the owner can know', values, errors)}
<label><input type="checkbox" name="valuable" value="yes"{' checked' if values.get('valuable') else ''}> Valuable</label>
<p><button>Add</button></p></form>"""
    return page(("Error: " if errors else "") + title, body, person)


def sign_in_form(values, errors):
    body = f"""{alert(errors)}<form method="post" action="/sign-in">
<input type="hidden" name="next" value="{escape(values.get('next', ''))}">
{field('user', 'Name', values, errors)}
{field('pin', 'PIN', {}, errors, 'password')}
<p><button>Sign in</button></p></form>"""
    return page(("Error: " if errors else "") + "Sign in", body)
