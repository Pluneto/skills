import argparse
import sys
from fractions import Fraction

from .book import Book, Mistake, exact, load
from .costing import Costs
from .needs import label, packs_for


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


def number(amount):
    return f"{round(float(amount), 3):f}".rstrip("0").rstrip(".")


def unit(book, item):
    return (book.recipes.get(item) or book.ingredients[item])["unit"]


def quarters(book, name, text):
    book.recipe(name)
    if text is None:
        return 4
    try:
        amount = Fraction(text)
    except (ValueError, ZeroDivisionError):
        amount = 0
    if amount <= 0:
        raise Mistake(f"bad amount '{text}'")
    return book.quarters_for(name, amount)


def show_cost(book, args):
    made = quarters(book, args.recipe, args.amount)
    costs = Costs(book)
    loss, total = costs.loss_and_total(args.recipe, made)
    yield f"{args.recipe}  {number(book.made(args.recipe, made))} {unit(book, args.recipe)}"
    for item, amount, cents in costs.lines(book.needs(args.recipe, made)):
        yield f"  {item}  {number(amount)} {unit(book, item)}  {money(cents)}"
    if book.recipe(args.recipe).get("loss"):
        yield f"  loss {book.recipe(args.recipe)['loss']}%  {money(loss)}"
    yield f"total  {money(total)}"


def show_shopping(book, args):
    wanted = []
    for text in args.wanted:
        name, _, amount = text.rpartition("=")
        wanted.append((name, quarters(book, name, amount)))
    total = 0
    for item, packs in packs_for(book, wanted).items():
        ingredient = book.ingredients[item]
        cents = int(packs * exact(ingredient["price"]) * 100)
        total += cents
        yield f"{item}  {packs} x {number(exact(ingredient['pack']))} {ingredient['unit']}  {money(cents)}"
    yield f"total  {money(total)}"


def show_label(book, args):
    book.recipe(args.recipe)
    order, allergens = label(book, args.recipe)
    yield f"Ingredients: {', '.join(order)}"
    yield f"Allergens: {', '.join(allergens) or 'none'}"


def show_impact(book, args):
    if args.ingredient not in book.ingredients:
        raise Mistake(f"no ingredient '{args.ingredient}'")
    try:
        price = Fraction(args.price)
    except (ValueError, ZeroDivisionError):
        price = -1
    if price < 0:
        raise Mistake(f"bad price '{args.price}'")
    now, then = Costs(book), Costs(book, {args.ingredient: price})
    changed = False
    for name in book.recipes:
        try:
            old, new = (costs.loss_and_total(name, 4)[1] for costs in (now, then))
        except (Mistake, ValueError, ZeroDivisionError) as problem:
            print(f"{name}: {problem}", file=sys.stderr)
            continue
        except KeyError as missing:
            print(f"{name}: {missing} is missing", file=sys.stderr)
            continue
        if old != new:
            changed = True
            yield f"{name}  {money(old)} -> {money(new)}"
    if not changed:
        yield "no change"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bakery")
    ap.add_argument("book")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cost = sub.add_parser("cost")
    cost.add_argument("recipe")
    cost.add_argument("amount", nargs="?")
    sub.add_parser("shopping").add_argument("wanted", nargs="+", metavar="RECIPE=AMOUNT")
    sub.add_parser("label").add_argument("recipe")
    impact = sub.add_parser("impact")
    impact.add_argument("ingredient")
    impact.add_argument("price")
    args = ap.parse_args(argv)
    show = {"cost": show_cost, "shopping": show_shopping, "label": show_label, "impact": show_impact}[args.cmd]
    try:
        lines = list(show(Book(load(args.book)), args))
    except (OSError, ValueError, Mistake) as problem:
        print(problem, file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0
