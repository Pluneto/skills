from folio import inline
from folio.document import texts
from folio.model import Heading


def outline(document):
    return [f"{'  ' * (block.level - 2)}{inline.plain(block.nodes)} #{block.id}" for block in document.blocks if isinstance(block, Heading)]


def addresses(nodes):
    for node in nodes:
        if node.kind == "link":
            yield node.text
        yield from addresses(node.inside)


def links(document):
    return [f"{part.text.place.path}:{part.text.place.line}: {address}" for part in texts(document) for address in addresses(part.nodes)]
