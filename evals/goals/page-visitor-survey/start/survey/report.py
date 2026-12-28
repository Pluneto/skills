import argparse
from collections import Counter

from survey.answers import read
from survey.form import load_form, questions


def report(form, rows):
    lines = [f"{len(rows)} questionnaires"]
    for question in questions(form):
        given = [row[question["id"]] for row in rows if row.get(question["id"])]
        lines.append(f"{question['text']} ({len(given)} answers)")
        if question["kind"] in ("one", "many"):
            counts = Counter(part for text in given for part in text.split("; "))
            lines += [f"  {option}: {counts[option]}" for option in question["options"]]
        elif question["kind"] == "number" and given:
            lines.append(f"  average {sum(map(int, given)) / len(given):.1f}")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="survey.report")
    ap.add_argument("form")
    ap.add_argument("answers")
    args = ap.parse_args()
    print(report(load_form(args.form), read(args.answers)[1]))
