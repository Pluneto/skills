import re

from folio import inline
from folio.model import Heading, Listing, Paragraph, Problem
from folio.reader import Reader


def texts(document):
    if document.title:
        yield document.title
    for block in document.blocks:
        if isinstance(block, (Heading, Paragraph)):
            yield block
        elif isinstance(block, Listing):
            yield from block.items


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def give_ids(headings):
    taken = set()
    for heading in headings:
        base = slug(inline.plain(heading.nodes))
        name, number = base, 1
        while name in taken:
            number += 1
            name = f"{base}-{number}"
        taken.add(name)
        heading.id = name


def open_document(path):
    document = Reader(path).read()
    for part in texts(document):
        part.nodes = inline.parse(part.text.raw, part.text.values,
                                  lambda message, part=part: document.problems.append(Problem(part.text.place, message)))
    give_ids([block for block in document.blocks if isinstance(block, Heading)])
    document.problems.sort(key=lambda problem: problem.place.line)
    return document
