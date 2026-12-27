import posixpath
import re
from dataclasses import dataclass
from urllib.parse import unquote

FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
INLINE = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)", re.S)
NAME = re.compile(r"\[\[([^\[\]|#\n]+)(?:#[^\[\]|\n]*)?(?:\|[^\[\]\n]*)?\]\]")
PATH = re.compile(r"\]\(\s*(?:<([^<>\n]*)>|([^\s()<>]+))(?:\s+(?:\"[^\"\n]*\"|'[^'\n]*'))?\s*\)")
SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")


@dataclass
class Link:
    kind: str
    start: int
    end: int
    written: str
    target: str


def code_spans(text):
    spans, fence, start, position = [], None, 0, 0
    for line in text.splitlines(keepends=True):
        found = FENCE.match(line)
        if fence is None and found:
            fence, start = found[1], position
        elif fence and found and found[1].startswith(fence) and not line.strip().strip(fence[0]):
            spans.append((start, position + len(line)))
            fence = None
        position += len(line)
    if fence:
        spans.append((start, len(text)))
    begin = 0
    for low, high in [*spans, (len(text), len(text))]:
        spans += [found.span() for found in INLINE.finditer(text, begin, low)]
        begin = high
    return spans


def find(text):
    code = code_spans(text)
    links = []
    for found in NAME.finditer(text):
        links.append(Link("name", *found.span(1), found[1], found[1].strip()))
    for found in PATH.finditer(text):
        group = 1 if found[1] is not None else 2
        written = found[group].partition("#")[0]
        if not written or written.startswith("/") or SCHEME.match(written):
            continue
        start = found.start(group)
        target = written if group == 1 else unquote(written)
        links.append(Link("angle" if group == 1 else "path", start, start + len(written), written, target))
    inside = [link for link in links if not any(low <= link.start < high for low, high in code)]
    return sorted(inside, key=lambda link: link.start)


def resolve(files, note, link):
    if link.kind != "name":
        path = posixpath.normpath(posixpath.join(posixpath.dirname(note), link.target))
        return path if path in files else None
    wanted = link.target.lower() + ".md"
    notes = [path for path in files if path.lower().endswith(".md")]
    for path in sorted(notes):
        if path.lower() == wanted:
            return path
    if "/" in wanted:
        return None
    named = [path for path in notes if posixpath.basename(path).lower() == wanted]
    return min(named, key=lambda path: (path.count("/"), path.lower()), default=None)
