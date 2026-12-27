from calendar import month_name
from dataclasses import replace
from html import escape
from urllib.parse import urlencode

from seeds.catalog import TYPES
from seeds.query import SORTS

PER_PAGE = 20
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


def filter_form(query):
    types = "".join(f'<label><input type="checkbox" name="type" value="{k}"{" checked" if k in query.types else ""}> '
                    f'{escape(v)}</label>' for k, v in TYPES.items())
    months = "".join(f'<option value="{n}"{" selected" if n == query.month else ""}>{name}</option>'
                     for n, name in enumerate(("Any month", *month_name[1:])))
    sorts = "".join(f'<option value="{k}"{" selected" if k == query.sort else ""}>{v}</option>' for k, v in SORTS.items())
    return f"""<form action="/" method="get"><p><label for="q">Search</label>
<input id="q" name="q" type="search" value="{escape(query.q)}"></p>
<fieldset><legend>Type</legend>{types}</fieldset>
<p><label for="month">Sow in</label><select id="month" name="month">{months}</select>
<label><input type="checkbox" name="stock" value="1"{" checked" if query.stock else ""}> Only what is still there</label></p>
<p><label for="sort">Sort by</label><select id="sort" name="sort">{sorts}</select>
<button type="submit">Show seeds</button></p></form>"""


def active(query):
    found = [(query.but(q=""), f'words "{query.q}"')] if query.q else []
    found += [(query.but(types=tuple(t for t in query.types if t != kind)), TYPES[kind]) for kind in query.types]
    if query.month:
        found.append((query.but(month=0), f"sow in {month_name[query.month]}"))
    if query.stock:
        found.append((query.but(stock=False), "only what is still there"))
    items = "".join(f"<li>{link('/', q.params(), f'Remove filter: {text}')}</li>" for q, text in found)
    return f"<ul>{items}</ul>" if items else ""


def listing(seeds, query):
    last = max(1, -(-len(seeds) // PER_PAGE))
    query = replace(query, page=min(query.page, last))
    parts = [filter_form(query), active(query)]
    if not seeds:
        parts.append(f"<p>No seeds found. {link('/', {}, 'Start again with all seeds')}</p>")
        return page("Our seeds", "\n".join(parts))
    first = (query.page - 1) * PER_PAGE
    shown = seeds[first:first + PER_PAGE]
    here = urlencode(query.params())
    rows = "".join(f"<li>{link(f'/seed/{s.id}', {'from': here} if here else {}, f'{s.name} (box {s.id})')}: "
                   f"{packets(s)}</li>" for s in shown)
    parts.append(f"<p>{first + 1} to {first + len(shown)} of {len(seeds)}</p><ul>{rows}</ul>")
    turns = [link("/", query.but(page=query.page + step).params(), text)
             for step, text in ((-1, "Previous page"), (1, "Next page")) if 1 <= query.page + step <= last]
    if turns:
        parts.append(f'<nav aria-label="Pages"><p>{" ".join(turns)}</p></nav>')
    parts.append(f"<p>{link('/seeds.csv', query.but().params(), 'Download this list')}</p>")
    return page("Our seeds", "\n".join(parts))


def detail(seed, back):
    return page(seed.name, f"""<dl><dt>Box</dt><dd>{seed.id}</dd>
<dt>Type</dt><dd>{escape(TYPES.get(seed.type, seed.type))}</dd>
<dt>Sow</dt><dd>{escape(seed.sow) or 'not known'}</dd>
<dt>Packets</dt><dd>{packets(seed)}</dd>
<dt>Notes</dt><dd>{escape(seed.notes) or 'none'}</dd></dl>
<p>{link('/', back.params(), 'Back to the list')}</p>""")


def missing():
    return page("Not found", f"<p>There is nothing at this address. {link('/', {}, 'See all seeds')}</p>")
