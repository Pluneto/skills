import gzip
import sys


def parts_of(file):
    try:
        while part := file.read1(65536):
            yield part
    except EOFError:
        return


def file_parts(path):
    if path == "-":
        yield from parts_of(sys.stdin.buffer)
        return
    with (gzip.open if path.endswith(".gz") else open)(path, "rb") as file:
        yield from parts_of(file)


def all_lines(paths):
    for path in paths:
        rest = b""
        for part in file_parts(path):
            *lines, rest = (rest + part).split(b"\n")
            yield from filter(None, map(readable, lines))
        if last := readable(rest):
            yield last


def readable(line):
    text = line.decode("utf-8", "replace").rstrip("\r")
    return text if text.strip() else ""
