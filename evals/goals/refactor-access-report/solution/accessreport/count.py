from collections import Counter
from math import ceil

from .lines import is_page_view, page_of, parse
from .pages import Pages
from .visits import Visits

DAY = 24 * 60 * 60


def percentile(values, share):
    wanted = max(ceil(values.total() * share / 100), 1)
    for value in sorted(values):
        wanted -= values[value]
        if wanted <= 0:
            return value
    return 0


class Numbers:
    def __init__(self):
        self.requests = self.views = self.visits = self.bytes = self.failed = 0
        self.visitors, self.millis = set(), Counter()

    def add(self, request):
        self.requests += 1
        self.bytes += request.size
        self.failed += request.status >= 500
        self.millis[request.millis] += 1

    def add_view(self, visitor):
        self.views += 1
        self.visitors.add(visitor)

    def finished(self, unreadable, pages):
        return {
            "requests": self.requests,
            "views": self.views,
            "visitors": len(self.visitors),
            "visits": self.visits,
            "bytes": self.bytes,
            "median": percentile(self.millis, 50),
            "slowest": percentile(self.millis, 95),
            "errors": 100 * self.failed / self.requests if self.requests else 0,
            "unreadable": unreadable,
            "pages": pages,
        }


def count_groups(lines, site, group_of):
    groups, visitors, unreadable, pages = {}, {}, 0, Pages()
    for line in lines:
        request = parse(line)
        if request is None:
            unreadable += 1
            continue
        if not request.path.startswith(site):
            continue
        time = int(request.time.timestamp())
        group = group_of(time)
        if group not in groups:
            groups[group] = Numbers()
        groups[group].add(request)
        if is_page_view(request):
            key = request.address, request.browser
            if key not in visitors:
                visitors[key] = len(visitors), Visits()
            visitor, visits = visitors[key]
            visits.add(time)
            groups[group].add_view(visitor)
            pages.add(group, page_of(request.path))
    for _, visits in visitors.values():
        for start in visits.starts:
            groups[group_of(start)].visits += 1
    return groups, unreadable, pages


def count(lines, site="", top=10):
    groups, unreadable, pages = count_groups(lines, site, lambda time: 0)
    return groups.get(0, Numbers()).finished(unreadable, pages.most_viewed(0, top))


def count_by_day(lines, site="", top=10):
    groups, unreadable, pages = count_groups(lines, site, lambda time: time // DAY)
    return [(day * DAY, groups[day].finished(0, pages.most_viewed(day, top))) for day in sorted(groups)], unreadable
