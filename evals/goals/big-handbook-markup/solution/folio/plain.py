import textwrap

from folio import inline
from folio.model import Contents, Heading, Listing, Literal, Table

WIDTH = 72


def line(nodes):
    parts = []
    for node in nodes:
        if node.kind == "link":
            label = line(node.inside)
            parts.append(label if label == node.text else f"{label} ({node.text})")
        elif node.kind == "note":
            parts.append(f"[{node.number}]")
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
    if isinstance(part, Table):
        return table(part)
    if isinstance(part, Contents):
        return "\n".join("  " * (h.level - 2) + line(inline.bare(h.nodes)) for h in part.entries)
    return wrap(line(part.nodes))


def table(part):
    rows = [[line(cell.nodes) for cell in row] for row in part.rows]
    widths = [max(map(len, column)) for column in zip(*rows)]
    right = [len(column) > 1 and all(cell.isdecimal() for cell in column[1:]) for column in zip(*rows)]
    rows[1:1] = [["-" * width for width in widths]] if rows else []
    return "\n".join("  ".join(cell.rjust(width) if side else cell.ljust(width) for cell, width, side in zip(row, widths, right)).rstrip()
                     for row in rows)


def render(document):
    parts = [line(document.title.nodes).upper()] if document.title else []
    parts += [block(part) for part in document.blocks]
    if document.notes:
        marks = [f"[{note.number}] " for note in document.notes]
        parts += [underlined("Notes", "="), "\n".join(wrap(line(note.inside), mark, " " * len(mark)) for mark, note in zip(marks, document.notes))]
    return "\n\n".join(parts) + "\n"
