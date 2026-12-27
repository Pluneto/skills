import csv
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from .days import read_day
from .money import euros, read_amount

LAST_OLD_YEAR = 2020
NAME = re.compile(r"(animals|costs)-(\d{4})\.csv")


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
    animal: Animal | None
    what: str
    amount: Decimal


@dataclass
class Records:
    animals: list = field(default_factory=list)
    bills: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    first_year: int | None = None


def read(folder):
    records = Records()
    found = sorted((match[1], int(match[2]), path) for path in Path(folder).iterdir() if (match := NAME.fullmatch(path.name)))
    records.first_year = min((year for _, year, _ in found), default=None)
    for sort, make, kept in (("animals", animal, records.animals), ("costs", bill, records.bills)):
        for year, path in [(year, path) for name, year, path in found if name == sort]:
            for line, row in rows(path, year):
                try:
                    kept.append(make(records, year, row))
                except ValueError as problem:
                    records.problems.append(f"{path.name} line {line}: {problem}")
    return records


def rows(path, year):
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file, delimiter=";" if year <= LAST_OLD_YEAR else ",", restval="")
        for row in reader:
            yield reader.line_num, row


def animal(records, year, row):
    left = read_day(row["left"]) if row["left"].strip() else None
    return Animal(year, row["number"].strip(), row["name"], row["kind"], read_day(row["arrived"]), left, row["how"].strip())


def bill(records, year, row):
    day = read_day(row["day"])
    amount = euros(read_amount(row["amount"], year <= LAST_OLD_YEAR), day)
    return Bill(day, owner(records, row["number"].strip(), day), row["what"], amount)


def owner(records, name, day):
    if not name:
        return None
    if "/" in name:
        fitting = [animal for animal in records.animals if animal.full == name]
    else:
        fitting = [animal for animal in records.animals if animal.number == name and animal.arrived <= day]
    if not fitting:
        raise ValueError(f"there is no animal {name}")
    return max(fitting, key=lambda animal: animal.arrived)
