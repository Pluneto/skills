from html import escape

STYLE = """body{font:1.1rem/1.5 system-ui;max-width:40rem;margin:auto;padding:1rem}
fieldset,.field{margin:1.5rem 0}label{display:block}.field label,legend{font-weight:600}
.error{color:#b00020}[role=alert]{border:2px solid #b00020;padding:1rem}button{font:inherit;padding:.5rem 1.5rem}"""


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{escape(title)}</title>
<style>{STYLE}</style></head>
<body><main>{body}</main></body>
</html>"""


def field(question, answer, error):
    name, text = escape(question["id"]), escape(question["text"])
    note = f'<p class="error" id="{name}-error">{escape(error)}</p>' if error else ""
    marks = f' aria-invalid="true" aria-describedby="{name}-error"' if error else ""
    if question["kind"] in ("one", "many"):
        kind = "radio" if question["kind"] == "one" else "checkbox"
        chosen = [answer] if question["kind"] == "one" else answer
        options = "".join(f'<label><input type="{kind}" name="{name}" value="{escape(o)}"'
                          f'{" checked" if o in chosen else ""}> {escape(o)}</label>' for o in question["options"])
        return f'<fieldset id="{name}"{marks}><legend>{text}</legend>{note}{options}</fieldset>'
    if question["kind"] == "long":
        control = f'<textarea id="{name}" name="{name}" rows="4"{marks}>\n{escape(answer)}</textarea>'
    else:
        mode = ' inputmode="numeric"' if question["kind"] == "number" else ""
        control = f'<input id="{name}" name="{name}" type="text"{mode} value="{escape(answer)}"{marks}>'
    return f'<div class="field"><label for="{name}">{text}</label>{note}{control}</div>'


def alert(form_questions, errors):
    links = "".join(f'<li><a href="#{escape(q["id"])}">{escape(q["text"])}</a> {escape(errors[q["id"]])}</li>'
                    for q in form_questions if q["id"] in errors)
    return f'<div role="alert"><h2>Please check these</h2><ul>{links}</ul></div>' if links else ""


def questionnaire(form, form_questions, answers, errors):
    parts = [f"<h1>{escape(form['title'])}</h1>", alert(form_questions, errors), '<form method="post" action="/">']
    for section in form["sections"]:
        parts.append(f"<h2>{escape(section['title'])}</h2>")
        parts += [field(q, answers[q["id"]], errors.get(q["id"])) for q in section["questions"]]
    parts.append('<p><button type="submit">Send</button></p></form>')
    return page(("Error: " if errors else "") + form["title"], "\n".join(parts))


def thanks(form):
    return page("Thank you", '<h1>Thank you</h1><p>Your answers have been sent.</p>'
                             '<p><a href="/">Start a new questionnaire</a></p>')


def missing():
    return page("Page not found", '<h1>Page not found</h1><p><a href="/">Go to the questionnaire</a></p>')
