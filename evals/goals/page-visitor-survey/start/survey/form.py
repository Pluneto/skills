import json
import re
from pathlib import Path

KINDS = ("text", "long", "number", "one", "many")


class FormError(ValueError):
    pass


def load_form(path):
    form = json.loads(Path(path).read_text(encoding="utf-8"))
    seen = set()
    for question in questions(form):
        if question["kind"] not in KINDS:
            raise FormError(f"question {question['id']}: unknown kind {question['kind']}")
        if question["id"] in seen:
            raise FormError(f"question {question['id']}: used twice")
        seen.add(question["id"])
    return form


def questions(form):
    return [q for section in form["sections"] for q in section["questions"]]


def read_answer(question, values):
    if question["kind"] == "many":
        return [option for option in question["options"] if option in values]
    return values[0].strip() if values else ""


def check(question, answer):
    if not answer:
        return "Please answer this question." if question.get("required") else None
    if question["kind"] == "number":
        low, high = question["min"], question["max"]
        if not re.fullmatch(r"[0-9]{1,9}", answer) or not low <= int(answer) <= high:
            return f"Give a whole number from {low} to {high}."
    if question["kind"] == "one" and answer not in question["options"]:
        return "Choose one of the answers."
    return None


def stored(question, answer):
    if question["kind"] == "many":
        return "; ".join(answer)
    if question["kind"] == "number" and answer:
        return str(int(answer))
    return answer
