import textwrap

from folio.model import Heading, Listing, Literal

WIDTH = 72


def line(nodes):
    parts = []
    for node in nodes:
        if node.kind == "link":
            label = line(node.inside)
            parts.append(label if label == node.text else f"{label} ({node.text})")
        else:
            parts.append(line(node.inside) if node.inside else node.text)
    return "".join(parts)


def wrap(text, first="", rest=""):
    return "\n".join(textwrap.wrap(text, WIDTH, initial_indent=first, subsequent_indent=rest,
                                   break_long_words=False, break_on_hyphens=False)) or first.rstrip()


def underlined(text, sign):
    return f"{text}\n{sign * len(text)}"


def block(part):
    if isinstance(part, Heading):
        return underlined(line(part.nodes), "=" if part.level == 2 else "-")
    if isinstance(part, Listing):
        marks = [f"{number}. " if part.ordered else "* " for number in range(1, len(part.items) + 1)]
        return "\n".join(wrap(line(item.nodes), mark, " " * len(mark)) for mark, item in zip(marks, part.items))
    if isinstance(part, Literal):
        return "\n".join(part.lines)
    return wrap(line(part.nodes))


def render(document):
    parts = [line(document.title.nodes).upper()] if document.title else []
    parts += [block(part) for part in document.blocks]
    return "\n\n".join(parts) + "\n"
