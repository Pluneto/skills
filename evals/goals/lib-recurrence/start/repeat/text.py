import re

from repeat.rule import Rule, RuleError, read_day

WORDS = {"daily": "day", "weekly": "week", "monthly": "month", "yearly": "year"}
DAY = r"\d{4}-\d\d-\d\d"
PATTERN = re.compile(rf"every (?:(\d+) )?(day|week|month|year)s? from ({DAY})(?:, (?:(\d+) times?|until ({DAY})))?")


def write(rule):
    word = WORDS[rule.freq]
    text = f"every {word}" if rule.every == 1 else f"every {rule.every} {word}s"
    text += f" from {rule.start}"
    if rule.count:
        text += f", {rule.count} {'time' if rule.count == 1 else 'times'}"
    if rule.until:
        text += f", until {rule.until}"
    return text


def parse(text):
    match = PATTERN.fullmatch(" ".join(text.split()))
    if not match:
        raise RuleError(f"can't read the rule {text!r}")
    every, word, start, count, until = match.groups()
    freq = next(freq for freq, name in WORDS.items() if name == word)
    return Rule(freq, read_day(start), int(every or 1), int(count) if count else None, read_day(until) if until else None)
