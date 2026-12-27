from html import escape
from urllib.parse import urlencode

from seeds.catalog import TYPES

STYLE = """body{font:1rem/1.5 system-ui;max-width:48rem;margin:auto;padding:1rem}
form{background:#f3f6ee;padding:1rem}label{margin-right:1rem}li{margin:.4rem 0}"""


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)} - Seed library</title>
<style>{STYLE}</style></head>
<body><main><h1>{escape(title)}</h1>
{body}</main></body>
</html>"""


def link(path, params, text):
    query = urlencode(params)
    return f'<a href="{escape(path + ("?" + query if query else ""))}">{escape(text)}</a>'


def packets(seed):
    if seed.packets is None:
        return "not counted, please ask"
    return "none left" if seed.packets == 0 else f"{seed.packets} left"


def listing(seeds, q, kind):
    params = {k: v for k, v in (("q", q), ("type", kind)) if v}
    here = urlencode(params)
    parts = [f"""<form action="/" method="get"><label for="q">Search</label>
<input id="q" name="q" type="search" value="{escape(q)}">
{f'<input type="hidden" name="type" value="{kind}">' if kind else ''}
<button type="submit">Search</button></form>"""]
    if kind:
        parts.append(f"<p>Only {escape(TYPES[kind])}. {link('/', {'q': q} if q else {}, 'Show all types')}</p>")
    if seeds:
        rows = "".join(f"<li>{link(f'/seed/{s.id}', {'from': here} if here else {}, f'{s.name} (box {s.id})')}: "
                       f"{packets(s)}</li>" for s in seeds)
        parts.append(f"<ul>{rows}</ul><p>{link('/seeds.csv', params, 'Download this list')}</p>")
    else:
        parts.append("<p>No seeds found.</p>")
    return page("Our seeds", "\n".join(parts))


def detail(seed, back):
    return page(seed.name, f"""<dl><dt>Box</dt><dd>{seed.id}</dd>
<dt>Type</dt><dd>{escape(TYPES.get(seed.type, seed.type))}</dd>
<dt>Sow</dt><dd>{escape(seed.sow) or 'not known'}</dd>
<dt>Packets</dt><dd>{packets(seed)}</dd>
<dt>Notes</dt><dd>{escape(seed.notes) or 'none'}</dd></dl>
<p>{link('/', back, 'Back to the list')}</p>""")


def missing():
    return page("Not found", f"<p>There is nothing at this address. {link('/', {}, 'See all seeds')}</p>")
