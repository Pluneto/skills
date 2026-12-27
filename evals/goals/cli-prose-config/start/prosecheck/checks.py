import re

from . import files


def word_list(values):
    words = list(values["words"])
    if values["word_file"]:
        words += [line.strip() for line in files.read(values["word_file"]).splitlines() if line.strip()]
    return words


def check(text, values, words):
    patterns = [(word, re.compile(rf"(?<!\w){re.escape(word)}(?!\w)", re.I)) for word in words]
    for number, line in enumerate(text.splitlines(), 1):
        if values["max_length"] and len(line) > values["max_length"]:
            yield number, f"{len(line)} characters, at most {values['max_length']}"
        if line != line.rstrip():
            yield number, "trailing space"
        for word, pattern in patterns:
            if pattern.search(line):
                yield number, f"avoid {word}"


def fix(text):
    return re.sub(r"[ \t]+(?=\r?\n|\Z)", "", text)
