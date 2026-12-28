import re
from urllib.parse import parse_qs, urlsplit

from seeds import views
from seeds.catalog import find, load
from seeds.export import to_csv
from seeds.query import read_query

HTML, CSV = "text/html; charset=utf-8", "text/csv; charset=utf-8"


def respond(target, path):
    address = urlsplit(target)
    seeds = load(path)
    if address.path == "/":
        query = read_query(address.query)
        return 200, HTML, views.listing(find(seeds, query), query)
    if address.path == "/seeds.csv":
        return 200, CSV, to_csv(find(seeds, read_query(address.query)))
    match = re.fullmatch(r"/seed/(\d{1,9})", address.path)
    seed = match and next((s for s in seeds if s.id == int(match[1])), None)
    if not seed:
        return 404, HTML, views.missing()
    return 200, HTML, views.detail(seed, read_query(parse_qs(address.query).get("from", [""])[0]))
