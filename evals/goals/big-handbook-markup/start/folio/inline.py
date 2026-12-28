import re
from dataclasses import dataclass, field

SIGN = re.compile(r"""
    \\(?P<escaped>[*_`{\\]|link:)
  | `(?P<code>[^`]+)`
  | \{(?P<value>[a-z][a-z0-9-]*)\}
  | link:(?P<address>[^\s\[\]]+)\[(?P<label>[^\]]*)\]
  | (?<!\w)\*(?P<strong>\S(?:.*?\S)?)\*(?!\w)
  | (?<!\w)_(?P<em>\S(?:.*?\S)?)_(?!\w)
""", re.VERBOSE)


@dataclass
class Node:
    kind: str
    text: str = ""
    inside: list = field(default_factory=list)


def add_text(nodes, text):
    if text and nodes and nodes[-1].kind == "text":
        nodes[-1].text += text
    elif text:
        nodes.append(Node("text", text))


def parse(raw, values, report):
    nodes, at = [], 0
    for match in iter(lambda: SIGN.search(raw, at), None):
        add_text(nodes, raw[at:match.start()])
        at = match.end()
        kind, found = match.lastgroup, match[match.lastgroup]
        if kind == "escaped":
            add_text(nodes, found)
        elif kind == "value":
            if found not in values:
                report(f"{{{found}}} is not set")
            add_text(nodes, values.get(found, ""))
        elif kind == "code":
            nodes.append(Node("code", found))
        elif kind == "label":
            nodes.append(Node("link", match["address"], parse(found or match["address"], values, report)))
        else:
            nodes.append(Node(kind, "", parse(found, values, report)))
    add_text(nodes, raw[at:])
    return nodes


def plain(nodes):
    return "".join(plain(node.inside) if node.inside else node.text for node in nodes)
