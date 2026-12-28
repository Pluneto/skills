import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .days import read_day
from .money import read_amount

LAST_OLD_YEAR = 2020
NAME = re.compile(r"animals-(\d{4})\.csv")


@dataclass
class Animal:
    year: int
    number: str
    name: str
    kind: str
    arrived: date
    left: date | None
    how: str

    @property
    def full(self):
        return f"{self.year}/{self.number}"


@dataclass
class Bill:
    day: date
    number: str
    what: str
    amount: float


def years(folder):
    return sorted(int(match[1]) for path in Path(folder).iterdir() if (match := NAME.fullmatch(path.name)))


def rows(folder, sort, year):
    path = Path(folder) / f"{sort}-{year}.csv"
    if not path.exists():
        return
    with open(path, newline="", encoding="utf-8-sig") as file:
        yield from csv.DictReader(file, delimiter=";" if year <= LAST_OLD_YEAR else ",")


def animals(folder, year):
    found = []
    for row in rows(folder, "animals", year):
        try:
            left = read_day(row["left"]) if row["left"] else None
            found.append(Animal(year, row["number"].strip(), row["name"], row["kind"], read_day(row["arrived"]), left, row["how"]))
        except ValueError:
            continue
    return found


def bills(folder, year):
    found = []
    for row in rows(folder, "costs", year):
        try:
            found.append(Bill(read_day(row["day"]), row["number"].strip(), row["what"], read_amount(row["amount"])))
        except ValueError:
            continue
    return found
