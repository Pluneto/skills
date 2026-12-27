import re
from urllib.parse import parse_qs, urlsplit

from seeds import views
from seeds.catalog import find, load, read_type
from seeds.export import to_csv

HTML, CSV = "text/html; charset=utf-8", "text/csv; charset=utf-8"


def read_query(query):
    params = parse_qs(query)
    q = " ".join(params.get("q", [""])[0].split())
    return q, read_type(params.get("type", [""])[0])


def respond(target, path):
    address = urlsplit(target)
    seeds = load(path)
    if address.path == "/":
        q, kind = read_query(address.query)
        return 200, HTML, views.listing(find(seeds, q, kind), q, kind)
    if address.path == "/seeds.csv":
        return 200, CSV, to_csv(find(seeds, *read_query(address.query)))
    match = re.fullmatch(r"/seed/(\d{1,9})", address.path)
    seed = match and next((s for s in seeds if s.id == int(match[1])), None)
    if not seed:
        return 404, HTML, views.missing()
    q, kind = read_query(parse_qs(address.query).get("from", [""])[0])
    return 200, HTML, views.detail(seed, {k: v for k, v in (("q", q), ("type", kind)) if v})
