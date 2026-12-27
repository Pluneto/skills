from html import escape

from folio import inline
from folio.model import Heading, Listing, Literal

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
        else:
            parts.append(f"<{TAGS[node.kind]}>{line(node.inside)}</{TAGS[node.kind]}>")
    return "".join(parts)


def block(part):
    if isinstance(part, Heading):
        return f'<h{part.level} id="{part.id}">{line(part.nodes)}</h{part.level}>'
    if isinstance(part, Listing):
        tag = "ol" if part.ordered else "ul"
        return f"<{tag}>" + "".join(f"<li>{line(item.nodes)}</li>" for item in part.items) + f"</{tag}>"
    if isinstance(part, Literal):
        return "<pre>" + escape("\n".join(part.lines)) + "</pre>"
    return f"<p>{line(part.nodes)}</p>"


def render(document):
    title = document.title
    name = escape(inline.plain(title.nodes)) if title else "Untitled"
    parts = [f"<h1>{line(title.nodes)}</h1>"] if title else []
    parts += [block(part) for part in document.blocks]
    body = "\n".join(parts)
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>{name}</title></head>
<body>
{body}
</body>
</html>
"""
