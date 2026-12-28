import calendar
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from heapq import merge
from itertools import islice

FREQS = ("daily", "weekly", "monthly", "yearly")
KEYS = ("freq", "start", "every", "count", "until", "on", "skip", "moved")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
PLACES = ("1st", "2nd", "3rd", "4th", "5th", "last")
MONTHLY = tuple(f"{place} {name}" for place in PLACES for name in WEEKDAYS)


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


def is_list(value):
    return isinstance(value, (list, tuple, set, frozenset))


def nth_weekday(year, month, words):
    place, name = words.split()
    first = date(year, month, 1).weekday()
    day = 1 + (WEEKDAYS.index(name) - first) % 7
    length = calendar.monthrange(year, month)[1]
    day += 7 * ((length - day) // 7 if place == "last" else PLACES.index(place))
    return date(year, month, day) if day <= length else None


@dataclass(frozen=True)
class Rule:
    freq: str
    start: date
    every: int = 1
    count: int | None = None
    until: date | None = None
    on: tuple = ()
    skip: tuple = ()
    moved: tuple = ()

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
        object.__setattr__(self, "on", self._read_on())
        if self.skip is None or not is_list(self.skip) or not all(map(is_day, self.skip)):
            raise RuleError("skip must be a list of dates")
        object.__setattr__(self, "skip", tuple(sorted(set(self.skip))))
        if not isinstance(self.moved, (Mapping, tuple)):
            raise RuleError("moved must be a dict of dates")
        moved = dict(self.moved)
        if not all(is_day(day) for pair in moved.items() for day in pair):
            raise RuleError("moved must be a dict of dates")
        object.__setattr__(self, "moved", tuple(sorted(moved.items())))

    def _read_on(self):
        if self.on is None or self.on == () or self.on == []:
            return ()
        names = {"weekly": WEEKDAYS, "monthly": MONTHLY}.get(self.freq)
        if names is None:
            raise RuleError("on is for weekly and monthly rules")
        if not is_list(self.on) or not all(name in names for name in self.on):
            raise RuleError(f"on must be a list of days such as {names[0]}")
        return tuple(name for name in names if name in self.on)

    def _steps(self):
        if self.on:
            steps = self._weekdays() if self.freq == "weekly" else self._month_days()
            yield from (day for day in steps if day >= self.start)
            return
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

    def _weekdays(self):
        week = self.start.toordinal() - self.start.weekday()
        while week <= date.max.toordinal():
            for name in self.on:
                day = week + WEEKDAYS.index(name)
                if 1 <= day <= date.max.toordinal():
                    yield date.fromordinal(day)
            week += 7 * self.every

    def _month_days(self):
        month = self.start.year * 12 + self.start.month - 1
        while month < (date.max.year + 1) * 12:
            days = {nth_weekday(month // 12, month % 12 + 1, words) for words in self.on}
            yield from sorted(days - {None})
            month += self.every

    def _planned(self):
        for day in islice(self._steps(), self.count):
            if self.until and day > self.until:
                return
            yield day

    def __iter__(self):
        moved = {old: new for old, new in self.moved if old not in self.skip}
        if moved:
            last, real = max(moved), set()
            for day in self._planned():
                if day > last:
                    break
                real.add(day)
            moved = {old: new for old, new in moved.items() if old in real}
        gone, previous = {*self.skip, *moved}, None
        for day in merge((day for day in self._planned() if day not in gone), sorted(moved.values())):
            if day != previous:
                yield day
            previous = day

    def __contains__(self, day):
        return is_day(day) and self.between(day, day) == [day]

    def first(self, n):
        return list(islice(self, n))

    def next(self, day):
        return next((found for found in self if found > day), None)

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
        for following in self._planned():
            if following >= day:
                break
            before, following = before + 1, None
        if following is None:
            return (self if before else None), None
        if not before:
            return None, self
        early = {"skip": tuple(d for d in self.skip if d < day), "moved": tuple(m for m in self.moved if m[0] < day)}
        late = {"skip": tuple(d for d in self.skip if d >= day), "moved": tuple(m for m in self.moved if m[0] >= day)}
        if self.count:
            return (replace(self, count=before, **early),
                    replace(self, start=following, count=self.count - before, **late))
        return replace(self, until=day - timedelta(days=1), **early), replace(self, start=following, **late)

    def as_dict(self):
        data = {"freq": self.freq, "start": self.start.isoformat()}
        if self.every != 1:
            data["every"] = self.every
        if self.count:
            data["count"] = self.count
        if self.until:
            data["until"] = self.until.isoformat()
        if self.on:
            data["on"] = list(self.on)
        if self.skip:
            data["skip"] = [day.isoformat() for day in self.skip]
        if self.moved:
            data["moved"] = {old.isoformat(): new.isoformat() for old, new in self.moved}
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
        if is_list(data.get("skip")):
            data["skip"] = [read_day(day) for day in data["skip"]]
        if isinstance(data.get("moved"), dict):
            data["moved"] = {read_day(old): read_day(new) for old, new in data["moved"].items()}
        return cls(**data)

    def __str__(self):
        from repeat.text import write
        return write(self)
