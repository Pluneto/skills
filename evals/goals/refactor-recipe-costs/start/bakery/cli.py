import argparse
import sys
from fractions import Fraction

from .book import Mistake, exact, load, quarters_for, recipe
from .costing import cost_lines, loss_cents
from .needs import label, packs_for


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


def number(amount):
    return f"{round(float(amount), 3):f}".rstrip("0").rstrip(".")


def unit(book, item):
    return (book["recipes"].get(item) or book["ingredients"][item])["unit"]


def quarters(book, name, text):
    recipe(book, name)
    if text is None:
        return 4
    try:
        amount = Fraction(text)
    except (ValueError, ZeroDivisionError):
        amount = 0
    if amount <= 0:
        raise Mistake(f"bad amount '{text}'")
    return quarters_for(book, name, amount)


def show_cost(book, args):
    made = quarters(book, args.recipe, args.amount)
    lines = cost_lines(book, args.recipe, made)
    total = sum(cents for _, _, cents in lines)
    loss = loss_cents(book, args.recipe, total)
    yield f"{args.recipe}  {number(exact(recipe(book, args.recipe)['makes']) * made / 4)} {unit(book, args.recipe)}"
    for item, amount, cents in lines:
        yield f"  {item}  {number(amount)} {unit(book, item)}  {money(cents)}"
    if recipe(book, args.recipe).get("loss"):
        yield f"  loss {recipe(book, args.recipe)['loss']}%  {money(loss)}"
    yield f"total  {money(total + loss)}"


def show_shopping(book, args):
    wanted = []
    for text in args.wanted:
        name, _, amount = text.rpartition("=")
        wanted.append((name, quarters(book, name, amount)))
    total = 0
    for item, packs in packs_for(book, wanted).items():
        ingredient = book["ingredients"][item]
        cents = int(packs * exact(ingredient["price"]) * 100)
        total += cents
        yield f"{item}  {packs} x {number(exact(ingredient['pack']))} {ingredient['unit']}  {money(cents)}"
    yield f"total  {money(total)}"


def show_label(book, args):
    recipe(book, args.recipe)
    order, allergens = label(book, args.recipe)
    yield f"Ingredients: {', '.join(order)}"
    yield f"Allergens: {', '.join(allergens) or 'none'}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bakery")
    ap.add_argument("book")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cost = sub.add_parser("cost")
    cost.add_argument("recipe")
    cost.add_argument("amount", nargs="?")
    sub.add_parser("shopping").add_argument("wanted", nargs="+", metavar="RECIPE=AMOUNT")
    sub.add_parser("label").add_argument("recipe")
    args = ap.parse_args(argv)
    show = {"cost": show_cost, "shopping": show_shopping, "label": show_label}[args.cmd]
    try:
        lines = list(show(load(args.book), args))
    except (OSError, ValueError, Mistake) as problem:
        print(problem, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0
