import csv
import json
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from pathlib import Path


class WarmError(Exception):
    def __init__(self, *problems):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class Meter:
    id: str
    unit: str = "kWh"
    readings: dict = field(default_factory=dict)

    @property
    def factor(self):
        return 1000 if self.unit == "MWh" else 1


@dataclass
class Tenancy:
    name: str
    first: date
    last: date | None


@dataclass
class Flat:
    id: str
    area: Fraction
    meters: list
    tenancies: list


@dataclass
class Year:
    name: str
    first: date
    last: date
    costs: Fraction


@dataclass
class House:
    folder: Path
    flats: list
    years: list

    def year(self, name):
        for year in self.years:
            if year.name == name:
                return year
        raise WarmError(f"there is no year {name} in house.json")


def read_day(text):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise WarmError(f"{text} is not a day such as 2025-12-31") from None


def read_readings(path, meters):
    with path.open(encoding="utf-8-sig", newline="") as file:
        for number, row in enumerate(csv.DictReader(file, delimiter=";"), 2):
            if row["meter"] not in meters:
                raise WarmError(f"{path.name}:{number}: there is no meter {row['meter']}")
            try:
                value = Fraction(row["value"].strip().replace(",", "."))
            except ValueError:
                raise WarmError(f"{path.name}:{number}: {row['value']} is not a number") from None
            meters[row["meter"]].readings[read_day(row["date"])] = value


def load(folder):
    folder = Path(folder)
    try:
        data = json.loads((folder / "house.json").read_text(encoding="utf-8"))
        flats = [Flat(flat["id"], Fraction(str(flat["area"])), [Meter(meter["id"], meter.get("unit", "kWh")) for meter in flat["meters"]],
                      sorted((Tenancy(entry["name"], read_day(entry["from"]), read_day(entry["to"]) if entry.get("to") else None)
                              for entry in flat["tenancies"]), key=lambda tenancy: tenancy.first)) for flat in data["flats"]]
        years = [Year(year["name"], read_day(year["from"]), read_day(year["to"]), sum(Fraction(str(cost)) for cost in year["costs"].values()))
                 for year in data["years"]]
        read_readings(folder / "readings.csv", {meter.id: meter for flat in flats for meter in flat.meters})
    except OSError as error:
        raise WarmError(f"{error.filename}: {error.strerror}") from None
    except (ValueError, KeyError) as error:
        raise WarmError(f"{folder}: can't be read: {error}") from None
    return House(folder, flats, years)
