from .days import nights, today
from .files import animals, bills, years
from .money import show
from .numbers import is_in_house


class Unknown(Exception):
    pass


def find(folder, name):
    year, _, number = name.partition("/")
    if number and year.isdigit():
        for animal in animals(folder, int(year)):
            if animal.number == number:
                return animal
    raise Unknown(f"no animal {name}")


def costs(folder, animal):
    return sum(bill.amount for year in years(folder) for bill in bills(folder, year) if bill.number.split("/")[-1] == animal.number)


def card(folder, name):
    animal = find(folder, name)
    left = f"{animal.left} {animal.how}" if animal.left else "-"
    return (f"{animal.full}  {animal.name}  {animal.kind}  arrived {animal.arrived}  left {left}  "
            f"nights {nights(animal.arrived, animal.left)}  costs {show(costs(folder, animal))}")


def long(folder, wanted):
    here = [(nights(animal.arrived, None), animal) for animal in animals(folder, today().year) if is_in_house(animal, today())]
    here.sort(key=lambda pair: (-pair[0], pair[1].number))
    return [f"{animal.full}  {animal.name}  {animal.kind}  {count} nights" for count, animal in here if count >= wanted]


def house(folder, day=None):
    day = day or today()
    here = [animal for animal in animals(folder, day.year) if is_in_house(animal, day)]
    here.sort(key=lambda animal: (animal.arrived, animal.number))
    return [f"{animal.full}  {animal.name}  {animal.kind}  since {animal.arrived}" for animal in here]
