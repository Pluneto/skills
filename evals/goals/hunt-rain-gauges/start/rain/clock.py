from datetime import date, datetime, timedelta

MORNING = timedelta(hours=7)
HOUR = timedelta(hours=1)


def read_day(text):
    return date.fromisoformat(text)


def read_moment(text):
    return datetime.fromisoformat(text).replace(tzinfo=None)


def rain_day(moment):
    """The rain day to which an hour belongs."""
    return (moment - MORNING).date()
