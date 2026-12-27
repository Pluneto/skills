import re
from dataclasses import dataclass, field

SIGN = re.compile(r"""
    \\(?P<escaped>[*_`{\\]|link:|note:(?=\[)|<<(?=[a-z0-9-]+(?:,[^>]*)?>>))
  | \\(?P<bar>\|)
  | \\(?P<bracket>[\[\]])
  | `(?P<code>[^`]+)`
  | \{(?P<value>[a-z][a-z0-9-]*)\}
  | (?P<note>note:\[)
  | <<(?P<id>[a-z0-9-]+)(?:,(?P<words>(?:(?!>>).)*))?>>
  | link:(?P<address>[^\s\[\]]+)\[(?P<label>[^\]]*)\]
  | (?<!\w)\*(?P<strong>\S(?:.*?\S)?)\*(?!\w)
  | (?<!\w)_(?P<em>\S(?:.*?\S)?)_(?!\w)
""", re.VERBOSE)
BRACKET = re.compile(r"\\.|[\[\]]")


@dataclass
class Node:
    kind: str
    text: str = ""
    inside: list = field(default_factory=list)
    number: int = 0


@dataclass
class Where:
    values: dict
    report: object
    heading: bool = False
    cell: bool = False
    note: bool = False


def add_text(nodes, text):
    if text and nodes and nodes[-1].kind == "text":
        nodes[-1].text += text
    elif text:
        nodes.append(Node("text", text))


def closing(raw, at):
    depth = 1
    for match in BRACKET.finditer(raw, at):
        depth += {"[": 1, "]": -1}.get(match[0], 0)
        if not depth:
            return match.start()
    return None


def parse(raw, where):
    nodes, at = [], 0
    for match in iter(lambda: SIGN.search(raw, at), None):
        add_text(nodes, raw[at:match.start()])
        at = match.end()
        kind = next(name for name in ("escaped", "bar", "bracket", "code", "value", "note", "id", "address", "strong", "em")
                    if match[name] is not None)
        found = match[kind]
        if kind == "escaped":
            add_text(nodes, found)
        elif kind in ("bar", "bracket"):
            add_text(nodes, found if (where.cell if kind == "bar" else where.note) else match[0])
        elif kind == "value":
            if found not in where.values:
                where.report(f"{{{found}}} is not set")
            add_text(nodes, where.values.get(found, ""))
        elif kind == "code":
            nodes.append(Node("code", found))
        elif kind == "note":
            at = note(raw, at, nodes, where)
        elif kind == "id":
            if where.heading:
                where.report(f"<<{found}>> can't stand in a heading")
            nodes.append(Node("ref", found, parse(match["words"].strip(), where) if match["words"] else []))
        elif kind == "address":
            nodes.append(Node("link", found, parse(match["label"] or found, where)))
        else:
            nodes.append(Node(kind, "", parse(found, where)))
    add_text(nodes, raw[at:])
    return nodes


def note(raw, at, nodes, where):
    end = closing(raw, at)
    if end is None:
        where.report("this note is never closed")
        return len(raw)
    if where.note:
        where.report("a note can't stand in a note")
    nodes.append(Node("note", "", parse(raw[at:end], Where(where.values, where.report, False, where.cell, True))))
    return end + 1


def plain(nodes):
    return "".join(plain(node.inside) if node.inside else node.text for node in nodes if node.kind != "note").strip()


def walk(nodes, kind):
    for node in nodes:
        if node.kind == kind:
            yield node
        yield from walk(node.inside, kind)


def bare(nodes):
    kept = []
    for node in nodes:
        if node.kind == "link":
            kept += bare(node.inside)
        elif node.kind != "note":
            kept.append(Node(node.kind, node.text, bare(node.inside)))
    while kept and kept[-1].kind == "text" and kept[-1].text != kept[-1].text.rstrip():
        kept[-1] = Node("text", kept[-1].text.rstrip())
    return kept
