from collections import Counter
from datetime import timedelta
from math import ceil

from .lines import is_page_view, page_of, parse

PAUSE = timedelta(minutes=30)


def percentile(values, share):
    return sorted(values)[max(ceil(len(values) * share / 100), 1) - 1] if values else 0


def visits(times):
    times = sorted(times)
    return 1 + sum(later - earlier > PAUSE for earlier, later in zip(times, times[1:]))


def count(lines, site=""):
    parsed = [parse(line) for line in lines]
    requests = [r for r in parsed if r and r.path.startswith(site)]
    views = [r for r in requests if is_page_view(r)]
    visitors = {}
    for view in views:
        visitors.setdefault((view.address, view.browser), []).append(view.time)
    millis = [r.millis for r in requests]
    return {
        "requests": len(requests),
        "views": len(views),
        "visitors": len(visitors),
        "visits": sum(visits(times) for times in visitors.values()),
        "bytes": sum(r.size for r in requests),
        "median": percentile(millis, 50),
        "slowest": percentile(millis, 95),
        "errors": 100 * sum(r.status >= 500 for r in requests) / len(requests) if requests else 0,
        "unreadable": parsed.count(None),
        "pages": Counter(page_of(view.path) for view in views).most_common(),
    }
