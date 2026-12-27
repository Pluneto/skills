import re
from dataclasses import dataclass, replace
from urllib.parse import parse_qs

from seeds.catalog import read_type

SORTS = {"name": "Name", "new": "Newest first", "packets": "Most packets first"}
LARGEST = 10**9


def number(text):
    text = text.strip()
    if not re.fullmatch("[0-9]+", text):
        return 0
    return int(text) if len(text) < 10 else LARGEST


@dataclass(frozen=True)
class Query:
    q: str = ""
    types: tuple = ()
    month: int = 0
    stock: bool = False
    sort: str = "name"
    page: int = 1

    def params(self):
        pairs = [("q", self.q)] if self.q else []
        pairs += [("type", kind) for kind in self.types]
        if self.month:
            pairs.append(("month", self.month))
        if self.stock:
            pairs.append(("stock", "1"))
        if self.sort != "name":
            pairs.append(("sort", self.sort))
        if self.page > 1:
            pairs.append(("page", self.page))
        return pairs

    def but(self, **changes):
        return replace(self, **{"page": 1, **changes})


def read_query(text):
    params = parse_qs(text)

    def first(name):
        return params.get(name, [""])[0].strip()
    month, sort = number(first("month")), first("sort")
    return Query(" ".join(first("q").split()),
                 tuple(dict.fromkeys(filter(None, map(read_type, params.get("type", []))))),
                 month if month <= 12 else 0, first("stock") == "1", sort if sort in SORTS else "name",
                 max(1, number(first("page"))))
