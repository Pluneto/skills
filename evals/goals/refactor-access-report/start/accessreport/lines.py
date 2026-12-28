import re
from collections import namedtuple
from datetime import datetime

LINE = re.compile(
    r'(\S+) \S+ \S+ \[(\d\d/\w{3}/\d{4}:\d\d:\d\d:\d\d [+-]\d{4})\] '
    r'"([A-Z]+) (\S+)(?: HTTP/[\d.]+)?" (\d{3}) (\d+|-) "[^"]*" "([^"]*)" (\d+\.\d+)')

Request = namedtuple("Request", "address time method path status size browser millis")


def page_of(path):
    page = path.split("?", 1)[0]
    return page.rstrip("/") or "/"


def parse(line):
    found = LINE.fullmatch(line)
    if not found:
        return None
    address, time, method, path, status, size, browser, seconds = found.groups()
    try:
        time = datetime.strptime(time, "%d/%b/%Y:%H:%M:%S %z")
    except ValueError:
        return None
    return Request(address, time, method, path, int(status), 0 if size == "-" else int(size), browser,
                   round(float(seconds) * 1000))


def is_robot(request):
    browser = request.browser.lower()
    return any(word in browser for word in ("bot", "crawler", "spider"))


def is_page_view(request):
    return request.method == "GET" and request.status in (200, 304) and not is_robot(request)
