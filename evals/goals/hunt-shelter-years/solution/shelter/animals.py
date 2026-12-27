from .days import nights, today
from .money import show
from .numbers import is_in_house


class Unknown(Exception):
    pass


def find(records, name):
    for animal in records.animals:
        if animal.full == name:
            return animal
    raise Unknown(f"no animal {name}")


def card(records, name):
    animal = find(records, name)
    left = f"{animal.left} {animal.how}" if animal.left else "-"
    costs = sum(bill.amount for bill in records.bills if bill.animal is animal)
    return (f"{animal.full}  {animal.name}  {animal.kind}  arrived {animal.arrived}  left {left}  "
            f"nights {nights(animal.arrived, animal.left)}  costs {show(costs)}")


def long(records, wanted):
    here = [(nights(animal.arrived, None), animal) for animal in records.animals if is_in_house(animal, today())]
    here.sort(key=lambda pair: (-pair[0], pair[1].full))
    return [f"{animal.full}  {animal.name}  {animal.kind}  {count} nights" for count, animal in here if count >= wanted]


def house(records, day=None):
    here = [animal for animal in records.animals if is_in_house(animal, day or today())]
    here.sort(key=lambda animal: (animal.arrived, animal.full))
    return [f"{animal.full}  {animal.name}  {animal.kind}  since {animal.arrived}" for animal in here]
