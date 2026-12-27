from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from itertools import islice

FREQS = ("daily", "weekly", "monthly", "yearly")
KEYS = ("freq", "start", "every", "count", "until")


class RuleError(ValueError):
    pass


def is_day(value):
    return isinstance(value, date) and not isinstance(value, datetime)


def is_number(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def read_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise RuleError(f"{text!r} is not a day such as 2026-03-03") from None


@dataclass(frozen=True)
class Rule:
    freq: str
    start: date
    every: int = 1
    count: int | None = None
    until: date | None = None

    def __post_init__(self):
        if self.freq not in FREQS:
            raise RuleError(f"freq must be one of {', '.join(FREQS)}")
        if not is_day(self.start):
            raise RuleError("start must be a date")
        if not is_number(self.every):
            raise RuleError("every must be a whole number from 1")
        if self.count is not None and not is_number(self.count):
            raise RuleError("count must be a whole number from 1")
        if self.until is not None and not is_day(self.until):
            raise RuleError("until must be a date")
        if self.count and self.until:
            raise RuleError("give count or until, not both")
        if self.until and self.until < self.start:
            raise RuleError("until must not be before start")

    def _steps(self):
        if self.freq in ("daily", "weekly"):
            step = timedelta(days=self.every * (7 if self.freq == "weekly" else 1))
            day = self.start
            while True:
                yield day
                if date.max - day < step:
                    return
                day += step
        months = self.every * (12 if self.freq == "yearly" else 1)
        month = self.start.year * 12 + self.start.month - 1
        while month < (date.max.year + 1) * 12:
            try:
                yield date(month // 12, month % 12 + 1, self.start.day)
            except ValueError:
                pass
            month += months

    def __iter__(self):
        for day in islice(self._steps(), self.count):
            if self.until and day > self.until:
                return
            yield day

    def __contains__(self, day):
        return is_day(day) and self.between(day, day) == [day]

    def first(self, n):
        return list(islice(self, n))

    def between(self, first, last):
        found = []
        for day in self:
            if day > last:
                break
            if day >= first:
                found.append(day)
        return found

    def split(self, day):
        before, following = 0, None
        for following in self:
            if following >= day:
                break
            before, following = before + 1, None
        if not before:
            return None, self
        if following is None:
            return self, None
        if self.count:
            return replace(self, count=before), replace(self, start=following, count=self.count - before)
        return replace(self, until=day - timedelta(days=1)), replace(self, start=following)

    def as_dict(self):
        data = {"freq": self.freq, "start": self.start.isoformat()}
        if self.every != 1:
            data["every"] = self.every
        if self.count:
            data["count"] = self.count
        if self.until:
            data["until"] = self.until.isoformat()
        return data

    @classmethod
    def from_dict(cls, data):
        unknown = set(data) - set(KEYS)
        if unknown:
            raise RuleError(f"unknown keys: {', '.join(sorted(unknown))}")
        if "freq" not in data or "start" not in data:
            raise RuleError("freq and start are needed")
        data = dict(data)
        for key in ("start", "until"):
            if data.get(key) is not None:
                data[key] = read_day(data[key])
        return cls(**data)

    def __str__(self):
        from repeat.text import write
        return write(self)
