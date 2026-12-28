from html import escape

from folio import inline
from folio.model import Contents, Heading, Listing, Literal, Table

TAGS = {"strong": "strong", "em": "em"}


def line(nodes):
    parts = []
    for node in nodes:
        if node.kind == "text":
            parts.append(escape(node.text))
        elif node.kind == "code":
            parts.append(f"<code>{escape(node.text)}</code>")
        elif node.kind == "link":
            parts.append(f'<a href="{escape(node.text)}">{line(node.inside)}</a>')
        elif node.kind == "ref":
            parts.append(f'<a href="#{node.text}">{line(node.inside)}</a>')
        elif node.kind == "note":
            parts.append(f'<sup><a id="ref-{node.number}" href="#note-{node.number}">{node.number}</a></sup>')
        else:
            parts.append(f"<{TAGS[node.kind]}>{line(node.inside)}</{TAGS[node.kind]}>")
    return "".join(parts)


def row(cells, tag):
    return "<tr>" + "".join(f"<{tag}>{line(cell.nodes)}</{tag}>" for cell in cells) + "</tr>"


def block(part):
    if isinstance(part, Heading):
        return f'<h{part.level} id="{part.id}">{line(part.nodes)}</h{part.level}>'
    if isinstance(part, Listing):
        tag = "ol" if part.ordered else "ul"
        return f"<{tag}>" + "".join(f"<li>{line(item.nodes)}</li>" for item in part.items) + f"</{tag}>"
    if isinstance(part, Literal):
        return "<pre>" + escape("\n".join(part.lines)) + "</pre>"
    if isinstance(part, Table):
        return "<table>" + "".join(row(cells, "td" if number else "th") for number, cells in enumerate(part.rows)) + "</table>"
    if isinstance(part, Contents):
        return '<ul class="toc">' + "".join(f'<li class="level-{h.level}"><a href="#{h.id}">{line(inline.bare(h.nodes))}</a></li>'
                                            for h in part.entries) + "</ul>"
    return f"<p>{line(part.nodes)}</p>"


def render(document):
    title = document.title
    name = escape(inline.plain(title.nodes)) if title else "Untitled"
    parts = [f"<h1>{line(title.nodes)}</h1>"] if title else []
    parts += [block(part) for part in document.blocks]
    if document.notes:
        parts.append('<ol class="notes">' + "".join(f'<li id="note-{n.number}">{line(n.inside)} <a href="#ref-{n.number}">back</a></li>'
                                                    for n in document.notes) + "</ol>")
    body = "\n".join(parts)
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>{name}</title></head>
<body>
{body}
</body>
</html>
"""
