import gzip
import sys


def content(path):
    if path == "-":
        return sys.stdin.buffer.read()
    if not path.endswith(".gz"):
        with open(path, "rb") as file:
            return file.read()
    parts = []
    with gzip.open(path, "rb") as file:
        try:
            while part := file.read1(65536):
                parts.append(part)
        except EOFError:
            pass
    return b"".join(parts)


def all_lines(paths):
    lines = []
    for path in paths:
        text = content(path).decode("utf-8", "replace")
        lines += [line.rstrip("\r") for line in text.split("\n") if line.strip()]
    return lines
