from html import escape

from desk.people import is_manager
from desk.rules import KINDS, charity_day, show_day, why_not_discard

STATES = {"here": "Here", "returned": "Returned", "charity": "Given to charity"}
STYLE = """body{font:1rem/1.5 system-ui;max-width:46rem;margin:auto;padding:1rem}
nav a,nav form{margin-right:1rem;display:inline}label{display:block;margin-top:1rem;font-weight:600}
[aria-invalid]{outline:2px solid #b00020}[role=alert]{border:2px solid #b00020;padding:1rem}"""


def token_field(person):
    return f'<input type="hidden" name="token" value="{escape(person["token"])}">'


def nav(person):
    if not person:
        return '<nav><a href="/">Things we found</a></nav>'
    return (f'<nav><a href="/">Public list</a> <a href="/desk">Everything</a> <a href="/desk/new">Add</a>'
            f'<form method="post" action="/sign-out">{token_field(person)}<button>Sign out {escape(person["user"])}</button></form></nav>')


def page(title, body, person=None):
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)} - Lost property</title>
<style>{STYLE}</style></head>
<body>{nav(person)}<main><h1>{escape(title)}</h1>
{body}</main></body>
</html>"""


def problem(title, text, person=None):
    return page(title, f"<p>{escape(text)}</p>", person)


def public_list(items, kind):
    kinds = " ".join(f'<a href="/?kind={k}">{v}</a>' for k, v in KINDS.items())
    rows = "".join(f'<li><a href="/items/{i["id"]}">{escape(i["what"])}</a>, found on {show_day(i["found"])}</li>' for i in items)
    return page("Things we found", f"<p>{kinds}</p>" + (f"<ul>{rows}</ul>" if rows else "<p>Nothing at the moment.</p>"))


def facts(item):
    return f"""<dl><dt>Kind</dt><dd>{escape(KINDS.get(item['kind'], item['kind']))}</dd>
<dt>Found</dt><dd>{show_day(item['found'])}, {escape(item['where'])}</dd>"""


def public_item(item):
    return page(item["what"], facts(item) + "</dl><p>Is this yours? Come to the desk, every day from 9 to 5.</p>")


def staff_list(items, person):
    rows = "".join(f'<tr><td>{i["id"]}</td><td><a href="/desk/items/{i["id"]}">{escape(i["what"])}</a></td>'
                   f'<td>{show_day(i["found"])}</td><td>{STATES[i["state"]]}</td></tr>' for i in items)
    return page("Everything", f"<table><tr><th>Number</th><th>What</th><th>Found</th><th>State</th></tr>{rows}</table>", person)


def staff_item(item, person):
    history = "".join(f"<li>{show_day(e['on'])}: {escape(e['did'])} by {escape(e['by'])}</li>" for e in item["history"])
    parts = [facts(item), f"""<dt>State</dt><dd>{STATES[item['state']]}</dd>
<dt>Private note</dt><dd>{escape(item['private']) or 'none'}</dd>
<dt>Valuable</dt><dd>{'yes' if item['valuable'] else 'no'}</dd></dl><h2>History</h2><ul>{history}</ul>"""]
    if item["state"] == "here" and is_manager(person):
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
