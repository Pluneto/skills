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
    earlier = set()
    for section in form["sections"]:
        for question in section["questions"]:
            if "show_if" in question:
                check_condition(question, earlier)
        earlier |= {question["id"] for question in section["questions"]}
    return form


def check_condition(question, earlier):
    rule = question["show_if"]
    if not isinstance(rule, dict) or not isinstance(rule.get("is"), list) or not isinstance(rule.get("question"), str):
        raise FormError(f"question {question['id']}: show_if needs a question and a list called is")
    if rule["question"] not in earlier:
        raise FormError(f"question {question['id']}: show_if must refer to a question in an earlier section")


def questions(form):
    return [q for section in form["sections"] for q in section["questions"]]


def asked(form, given):
    found = {}
    for question in questions(form):
        rule = question.get("show_if")
        if rule:
            source = found.get(rule["question"])
            answer = stored(source, given[source["id"]]) if source else ""
            parts = given[source["id"]] if source and source["kind"] == "many" else [answer]
            if not answer or not set(parts) & {str(value) for value in rule["is"]}:
                continue
        found[question["id"]] = question
    return found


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
