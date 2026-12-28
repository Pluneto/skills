import json
import re
from urllib.parse import quote

from desk import claims, pages, rules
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
        return Reply(200, pages.public_list([i for i in self.public_items() if not kind or i["kind"] == kind], kind,
                                            claims.reserved(self.store.read())))

    def public_item(self, request, number):
        item = self.store.item(int(number))
        if not item or item["state"] != "here":
            raise not_found()
        return Reply(200, pages.public_item(item, item["id"] in claims.reserved(self.store.read())))

    def items_json(self, request):
        taken = claims.reserved(self.store.read())
        listed = [{"id": i["id"], "what": i["what"], "kind": i["kind"], "found": i["found"], "where": i["where"],
                   "reserved": i["id"] in taken} for i in self.public_items()]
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
        return Reply(200, pages.staff_item(item, request.person, claims.open_claims(self.store.read(), item["id"])))

    def discard(self, request, number):
        if not is_manager(request.person):
            raise forbidden(request.person)
        with self.store.changing() as data:
            item = next((upgrade(r) for r in data["items"] if r["id"] == int(number)), None)
            if not item:
                raise not_found(request.person)
            why = rules.why_not_discard(item)
            if not why and claims.open_claims(data, item["id"]):
                why = "Somebody has claimed this."
            if why:
                raise refuse(why, request.person)
            item["state"] = "charity"
            note(item, rules.today(), "given to charity", request.person["user"])
            put(data, item)
        return redirect(f"/desk/items/{item['id']}")

    def claimable(self, data, number):
        item = claims.find_item(data, int(number))
        if not item or item["state"] != "here":
            raise not_found()
        if item["id"] in claims.reserved(data):
            raise refuse("This is reserved for somebody who has shown that it is theirs.")
        return item

    def claim(self, request, number):
        if request.method == "GET":
            return Reply(200, pages.claim_form(self.claimable(self.store.read(), number), {}, {}))
        values = {name: request.value(name) for name in ("name", "contact", "proof")}
        with self.store.changing() as data:
            item = self.claimable(data, number)
            errors = claims.check_claim(values)
            if errors:
                raise Reply(422, pages.claim_form(item, values, errors))
            why = claims.why_not_claim(data, item["id"], values["contact"])
            if why:
                raise refuse(why)
            made = claims.make(data, item["id"], values, rules.today())
        return redirect(f"/claims/{made['code']}")

    def known_claim(self, data, code, person=None):
        claim = claims.find(data, code)
        if not claim:
            raise not_found(person)
        return claim, claims.find_item(data, claim["item"])

    def visitor_claim(self, request, code):
        return Reply(200, pages.visitor_claim(*self.known_claim(self.store.read(), code)))

    def withdraw(self, request, code):
        with self.store.changing() as data:
            claim, _ = self.known_claim(data, code)
            if claim["state"] not in claims.OPEN:
                raise refuse(f"This claim is {claim['state']}.")
            claims.step(data, claim, "withdrawn", "withdrawn", "visitor", rules.today())
        return redirect(f"/claims/{code}")

    def claim_list(self, request):
        data = self.store.read()
        waiting = sorted((c for c in data["claims"] if c["state"] == "waiting"), key=lambda c: c["made"])
        accepted = sorted((c for c in data["claims"] if c["state"] == "accepted"), key=claims.last_day)
        return Reply(200, pages.claim_list(waiting, accepted, {i["id"]: i for i in self.store.items()}, request.person))

    def claim_page(self, data, claim, item, person, errors=None, values=None):
        return pages.staff_claim(claim, item, person, is_manager(person) or not item["valuable"],
                                 item["id"] in claims.reserved(data), errors, values)

    def staff_claim(self, request, code):
        data = self.store.read()
        return Reply(200, self.claim_page(data, *self.known_claim(data, code, request.person), request.person))

    def deciding(self, data, request, code):
        claim, item = self.known_claim(data, code, request.person)
        if item["valuable"] and not is_manager(request.person):
            raise forbidden(request.person)
        if claim["state"] != "waiting":
            raise refuse(f"This claim is {claim['state']}.", request.person)
        return claim, item

    def accept(self, request, code):
        with self.store.changing() as data:
            claim, item = self.deciding(data, request, code)
            if item["id"] in claims.reserved(data):
                raise refuse("Another claim for this has been accepted.", request.person)
            claims.accept(data, claim, request.person["user"], rules.today())
        return redirect(f"/desk/claims/{code}")

    def decline(self, request, code):
        reason = request.value("reason")
        with self.store.changing() as data:
            claim, item = self.deciding(data, request, code)
            if not 5 <= len(reason) <= 200:
                errors = {"reason": "Give a reason, in 5 to 200 characters."}
                raise Reply(422, self.claim_page(data, claim, item, request.person, errors, {"reason": reason}))
            claims.decline(data, claim, reason, request.person["user"], rules.today())
        return redirect(f"/desk/claims/{code}")

    def collect(self, request, code):
        paper = request.value("paper")
        with self.store.changing() as data:
            claim, item = self.known_claim(data, code, request.person)
            if claim["state"] != "accepted":
                raise refuse(f"This claim is {claim['state']}.", request.person)
            if paper not in claims.PAPERS:
                errors = {"paper": "Choose the paper they have shown."}
                raise Reply(422, self.claim_page(data, claim, item, request.person, errors, {"paper": paper}))
            claims.collect(data, claim, paper, request.person["user"], rules.today())
        return redirect(f"/desk/claims/{code}")


ROUTES = [
    (r"/", ("GET",), False, Desk.home),
    (r"/items\.json", ("GET",), False, Desk.items_json),
    (r"/items/(\d{1,9})", ("GET",), False, Desk.public_item),
    (r"/items/(\d{1,9})/claim", ("GET", "POST"), False, Desk.claim),
    (r"/claims/(\w{10})", ("GET",), False, Desk.visitor_claim),
    (r"/claims/(\w{10})/withdraw", ("POST",), False, Desk.withdraw),
    (r"/desk/claims", ("GET",), True, Desk.claim_list),
    (r"/desk/claims/(\w{10})", ("GET",), True, Desk.staff_claim),
    (r"/desk/claims/(\w{10})/accept", ("POST",), True, Desk.accept),
    (r"/desk/claims/(\w{10})/decline", ("POST",), True, Desk.decline),
    (r"/desk/claims/(\w{10})/collect", ("POST",), True, Desk.collect),
    (r"/sign-in", ("GET", "POST"), False, Desk.sign_in),
    (r"/sign-out", ("POST",), True, Desk.sign_out),
    (r"/desk", ("GET",), True, Desk.staff_list),
    (r"/desk/new", ("GET", "POST"), True, Desk.new),
    (r"/desk/items/(\d{1,9})", ("GET",), True, Desk.staff_item),
    (r"/desk/items/(\d{1,9})/discard", ("POST",), True, Desk.discard),
]


def answer(desk, request):
    if request.person:
        request.person["waiting"] = sum(claim["state"] == "waiting" for claim in desk.store.claims())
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
