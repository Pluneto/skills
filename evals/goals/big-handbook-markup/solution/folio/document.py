import re

from folio import inline
from folio.model import Contents, Heading, Listing, Paragraph, Problem, Table
from folio.reader import Reader


def texts(document):
    if document.title:
        yield document.title
    for block in document.blocks:
        if isinstance(block, (Heading, Paragraph)):
            yield block
        elif isinstance(block, Listing):
            yield from block.items
        elif isinstance(block, Table):
            for row in block.rows:
                yield from row


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def give_ids(headings, report, reserved):
    taken = set(reserved)
    for heading in headings:
        if heading.given and heading.given.raw in taken:
            report(heading.given.place, f"[[{heading.given.raw}]] is used already")
        elif heading.given:
            heading.id = heading.given.raw
            taken.add(heading.id)
    for heading in headings:
        if heading.id:
            continue
        base = slug(inline.plain(heading.nodes))
        name, number = base, 1
        while name in taken:
            number += 1
            name = f"{base}-{number}"
        taken.add(name)
        heading.id = name


def open_document(path, chosen=None):
    document = Reader(path, chosen).read()
    tables = {id(cell) for block in document.blocks if isinstance(block, Table) for row in block.rows for cell in row}

    def report(place, message):
        document.problems.append(Problem(place, message))
    for part in texts(document):
        where = inline.Where(part.text.values, lambda message, part=part: report(part.text.place, message),
                             isinstance(part, Heading), id(part) in tables)
        part.nodes = inline.parse(part.text.raw, where)
    headings = [block for block in document.blocks if isinstance(block, Heading)]
    notes = sum(1 for part in texts(document) for _ in inline.walk(part.nodes, "note"))
    give_ids(headings, report, {f"{kind}-{number}" for kind in ("note", "ref") for number in range(1, notes + 1)})
    known = {heading.id: heading for heading in headings}
    for part in texts(document):
        for node in inline.walk(part.nodes, "ref"):
            if node.text not in known:
                report(part.text.place, f"there is no section {node.text}")
            elif not node.inside:
                node.inside = inline.bare(known[node.text].nodes)
        for node in inline.walk(part.nodes, "note"):
            document.notes.append(node)
            node.number = len(document.notes)
    for block in document.blocks:
        if isinstance(block, Contents):
            block.entries = [heading for heading in headings if heading.level < 4]
    document.problems.sort(key=lambda problem: problem.place.order)
    return document
