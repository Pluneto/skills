from datetime import date, datetime, timedelta, timezone

WINTER = timezone(timedelta(hours=1))
MORNING = timedelta(hours=7)
HOUR = timedelta(hours=1)


def read_day(text):
    return date.fromisoformat(text)


def read_moment(text):
    """A time in winter time; without an offset it is winter time already."""
    moment = datetime.fromisoformat(text)
    return (moment.replace(tzinfo=WINTER) if moment.tzinfo is None else moment.astimezone(WINTER)).replace(tzinfo=None)


def rain_day(end):
    """The rain day of the hour that ends at this time."""
    return (end - HOUR - MORNING).date()
