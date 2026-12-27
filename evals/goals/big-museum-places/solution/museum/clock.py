import os
from datetime import datetime, timezone


def now():
    text = os.environ.get("MUSEUM_NOW")
    moment = datetime.fromisoformat(text) if text else datetime.now(timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
