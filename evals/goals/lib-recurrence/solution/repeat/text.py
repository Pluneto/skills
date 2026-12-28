import re

from repeat.rule import Rule, RuleError, read_day

WORDS = {"daily": "day", "weekly": "week", "monthly": "month", "yearly": "year"}
DAY = r"\d{4}-\d\d-\d\d"
PATTERN = re.compile(rf"every (?:(\d+) )?(day|week|month|year)s?(?: on ([a-z0-9 ]+(?:, ?[a-z0-9 ]+)*))? from ({DAY})"
                     rf"(?:, (?:(\d+) times?|until ({DAY})))?((?:, not {DAY})*)((?:, moved {DAY} to {DAY})*)")


def write(rule):
    word = WORDS[rule.freq]
    text = f"every {word}" if rule.every == 1 else f"every {rule.every} {word}s"
    if rule.on:
        text += f" on {', '.join(rule.on)}"
    text += f" from {rule.start}"
    if rule.count:
        text += f", {rule.count} {'time' if rule.count == 1 else 'times'}"
    if rule.until:
        text += f", until {rule.until}"
    text += "".join(f", not {day}" for day in rule.skip)
    return text + "".join(f", moved {old} to {new}" for old, new in rule.moved)


def parse(text):
    match = PATTERN.fullmatch(" ".join(text.split()))
    if not match:
        raise RuleError(f"can't read the rule {text!r}")
    every, word, on, start, count, until, skip, moved = match.groups()
    freq = next(freq for freq, name in WORDS.items() if name == word)
    return Rule(freq, read_day(start), int(every or 1), int(count) if count else None, read_day(until) if until else None,
                [name.strip() for name in on.split(",")] if on else [],
                [read_day(day) for day in re.findall(DAY, skip)],
                {read_day(old): read_day(new) for old, new in re.findall(rf"({DAY}) to ({DAY})", moved)})
