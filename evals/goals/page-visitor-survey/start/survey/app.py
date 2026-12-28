from http import HTTPStatus
from urllib.parse import parse_qs

from survey import answers, pages
from survey.form import check, load_form, questions, read_answer, stored


def read_post(environ):
    size = int(environ.get("CONTENT_LENGTH") or 0)
    return parse_qs(environ["wsgi.input"].read(size).decode("utf-8", "replace"), keep_blank_values=True)


def handle(form, answers_path, environ):
    path, method = environ.get("PATH_INFO") or "/", environ["REQUEST_METHOD"]
    asked = questions(form)
    if path == "/thanks":
        return 200, pages.thanks(form), []
    if path != "/":
        return 404, pages.missing(), []
    if method != "POST":
        return 200, pages.questionnaire(form, asked, {q["id"]: read_answer(q, []) for q in asked}, {}), []
    post = read_post(environ)
    given = {q["id"]: read_answer(q, post.get(q["id"], [])) for q in asked}
    errors = {q["id"]: problem for q in asked if (problem := check(q, given[q["id"]]))}
    if errors:
        return 422, pages.questionnaire(form, asked, given, errors), []
    answers.append(answers_path, {q["id"]: stored(q, given[q["id"]]) for q in asked})
    return 303, "", [("Location", "/thanks")]


def make_app(form_path, answers_path):
    form = load_form(form_path)

    def app(environ, start_response):
        status, text, headers = handle(form, answers_path, environ)
        body = text.encode("utf-8")
        start_response(f"{status} {HTTPStatus(status).phrase}",
                       [("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store"),
                        ("Content-Length", str(len(body))), *headers])
        return [body]
    return app
