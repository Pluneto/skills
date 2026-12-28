from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc


def zone_of(data):
    return ZoneInfo(data.get("zone") or "Europe/Dublin")


def parse(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def stamp(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def from_local(day, clock, zone):
    return datetime.combine(date.fromisoformat(day), time.fromisoformat(clock), tzinfo=zone).astimezone(UTC)


def window(first_day, last_day, zone):
    begin = datetime.combine(date.fromisoformat(first_day), time.min, tzinfo=zone)
    end = datetime.combine(date.fromisoformat(last_day) + timedelta(days=1), time.min, tzinfo=zone)
    return begin.astimezone(UTC), end.astimezone(UTC)
