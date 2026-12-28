import json
import re
from urllib.parse import quote

from desk import pages, rules
from desk.people import COOKIE, Sessions, is_manager
from desk.store import Store, note, put, upgrade
from desk.web import Reply, Request, forbidden, not_found, redirect, refuse

FIELDS = ("what", "kind", "found", "where", "private")


class Desk:
    def __init__(self, folder):
        self.store = Store(folder)
        self.sessions = Sessions(self.store)

    def public_items(self):
        items = [item for item in self.store.items() if item["state"] == "here"]
        return sorted(items, key=lambda item: (item["found"], item["id"]), reverse=True)

    def home(self, request):
        kind = request.query.get("kind", [""])[0]
        return Reply(200, pages.public_list([i for i in self.public_items() if not kind or i["kind"] == kind], kind))

    def public_item(self, request, number):
        item = self.store.item(int(number))
        if not item or item["state"] != "here":
            raise not_found()
        return Reply(200, pages.public_item(item))

    def items_json(self, request):
        listed = [{"id": i["id"], "what": i["what"], "kind": i["kind"], "found": i["found"], "where": i["where"]}
                  for i in self.public_items()]
        return Reply(200, json.dumps({"items": listed}, ensure_ascii=False), "application/json")

    def sign_in(self, request):
        if request.method == "GET":
            return Reply(200, pages.sign_in_form({"next": request.query.get("next", [""])[0]}, {}))
        key = self.sessions.sign_in(request.value("user"), request.value("pin"))
        if not key:
            values = {"user": request.value("user"), "next": request.value("next")}
            return Reply(422, pages.sign_in_form(values, {"user": "This name and PIN don't go together."}))
        target = request.value("next")
        safe = re.fullmatch(r"/desk(/[\w./-]*)?", target)
        return redirect(target if safe else "/desk", [("Set-Cookie", f"{COOKIE}={key}; Path=/; HttpOnly; SameSite=Strict")])

    def sign_out(self, request):
        self.sessions.sign_out(request.person["key"])
        return redirect("/", [("Set-Cookie", f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")])

    def staff_list(self, request):
        items = sorted(self.store.items(), key=lambda item: item["id"], reverse=True)
        return Reply(200, pages.staff_list(items, request.person))

    def new(self, request):
        if request.method == "GET":
            return Reply(200, pages.item_form({"found": rules.today().isoformat()}, {}, request.person))
        values = {name: request.value(name) for name in FIELDS}
        values["valuable"] = request.value("valuable") == "yes"
        errors = rules.check_item(values)
        if errors:
            return Reply(422, pages.item_form(values, errors, request.person))
        with self.store.changing() as data:
            item = {"id": data["next"], **values, "state": "here", "history": []}
            note(item, rules.today(), "added", request.person["user"])
            data["next"] += 1
            data["items"].append(item)
        return redirect(f"/desk/items/{item['id']}")

    def staff_item(self, request, number):
        item = self.store.item(int(number))
        if not item:
            raise not_found(request.person)
        return Reply(200, pages.staff_item(item, request.person))

    def discard(self, request, number):
        if not is_manager(request.person):
            raise forbidden(request.person)
        with self.store.changing() as data:
            item = next((upgrade(r) for r in data["items"] if r["id"] == int(number)), None)
            if not item:
                raise not_found(request.person)
            why = rules.why_not_discard(item)
            if why:
                raise refuse(why, request.person)
            item["state"] = "charity"
            note(item, rules.today(), "given to charity", request.person["user"])
            put(data, item)
        return redirect(f"/desk/items/{item['id']}")


ROUTES = [
    (r"/", ("GET",), False, Desk.home),
    (r"/items\.json", ("GET",), False, Desk.items_json),
    (r"/items/(\d{1,9})", ("GET",), False, Desk.public_item),
    (r"/sign-in", ("GET", "POST"), False, Desk.sign_in),
    (r"/sign-out", ("POST",), True, Desk.sign_out),
    (r"/desk", ("GET",), True, Desk.staff_list),
    (r"/desk/new", ("GET", "POST"), True, Desk.new),
    (r"/desk/items/(\d{1,9})", ("GET",), True, Desk.staff_item),
    (r"/desk/items/(\d{1,9})/discard", ("POST",), True, Desk.discard),
]


def answer(desk, request):
    for pattern, methods, staff, view in ROUTES:
        match = re.fullmatch(pattern, request.path)
        if not match:
            continue
        if request.method not in methods:
            return Reply(405, pages.problem("Not possible", "This page can't do that."), headers=[("Allow", ", ".join(methods))])
        if staff and not request.person:
            return redirect("/sign-in?next=" + quote(request.path))
        if staff and request.method == "POST" and request.value("token") != request.person["token"]:
            return forbidden(request.person)
        return view(desk, request, *match.groups())
    return not_found(request.person)


def make_app(folder):
    desk = Desk(folder)

    def app(environ, start_response):
        try:
            reply = answer(desk, Request(environ, desk.sessions))
        except Reply as early:
            reply = early
        return reply.send(start_response)
    return app
