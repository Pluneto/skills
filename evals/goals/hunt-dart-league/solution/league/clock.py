from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from league import LeagueError


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_moment(text):
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        raise LeagueError("played must be a time such as 2026-03-06T20:00:00+01:00") from None
    if moment.tzinfo is None:
        raise LeagueError("played needs an offset such as +01:00 or Z")
    return moment


def read_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise LeagueError(f"{text} is not a day such as 2026-03-06") from None


def day_of(played, zone):
    return read_moment(played).astimezone(ZoneInfo(zone)).date()


def from_the_pub(text, zone):
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise LeagueError("played must be a time such as 2026-03-06 20:00") from None
    return moment.replace(tzinfo=ZoneInfo(zone)).isoformat()


def season_of(day):
    return day.year + 1 if day.month >= 8 else day.year
